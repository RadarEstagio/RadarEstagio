from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import BaseModel

from radar.collectors.errors import ErroDeColeta
from radar.domain.models import (
    AreaDeInteresse,
    ChaveDaVaga,
    ExtracaoDaVaga,
    Modalidade,
    OrigemDoAnuncio,
    Perfil,
    PerguntaDeFeedback,
    RecusasDoUsuario,
    ResultadoMatch,
    Usuario,
    Vaga,
)
from radar.matching.errors import ErroDeAvaliacao
from radar.matching.lotes import ExtratorEmLotes
from radar.matching.regras import AVISO_DESCRICAO_INCOMPLETA, LIMITE_DESCRICAO_INCOMPLETA
from radar.notification.telegram import DestinatarioRecusouAMensagem, ErroDeNotificacao
from radar.pipeline import (
    ParametrosDaExecucao,
    ResumoDaExecucao,
    candidatas_de_algum_perfil,
    coleta_completa,
    executar,
    manter_descricoes_como_estao,
)
from radar.settings import Settings
from radar.storage.errors import ErroDeArmazenamento
from radar.storage.memoria import RepositorioDoModoLocal, RepositorioEmMemoria

AGORA_DE_TESTE = datetime(2026, 8, 26, 10, 23, tzinfo=UTC)
URL_DE_RASTREIO = "https://projeto.supabase.co/functions/v1/ir"
ID_USUARIO = UUID(int=1)
ID_OUTRO_USUARIO = UUID(int=2)
DESCRICAO_SEM_SINAL_DE_AREA = (
    "Bolsa auxílio, vale transporte, seguro de vida e acompanhamento de um supervisor "
    "durante todo o contrato."
)
ORIGEM_LIDA_NA_PAGINA_DA_ADZUNA = OrigemDoAnuncio(parceiro="SourceStack", id_do_parceiro="506674")


def vaga(numero: int, titulo: str = "Estágio Python", fonte: str = "adzuna") -> Vaga:
    return Vaga(
        id_externo=str(numero),
        fonte=fonte,
        titulo=titulo,
        empresa=f"Empresa {numero}",
        localizacao="Rio de Janeiro",
        descricao=DESCRICAO_SEM_SINAL_DE_AREA,
        url=f"https://exemplo.com/vaga/{numero}",
        publicada_em=datetime(2026, 8, 25, tzinfo=UTC),
        modalidade=Modalidade.REMOTO,
        origem=ORIGEM_LIDA_NA_PAGINA_DA_ADZUNA if fonte == "adzuna" else None,
    )


def perfil_exemplo() -> Perfil:
    return Perfil(
        curso="Engenharia de Software",
        periodo=4,
        habilidades=["Python"],
        cidade="Rio de Janeiro, RJ",
        modalidade=Modalidade.REMOTO,
    )


class ColetorFalso:
    def __init__(self, vagas: list[Vaga]) -> None:
        self._vagas = vagas

    def coletar(self) -> list[Vaga]:
        return self._vagas


class ExtratorFalso:
    def __init__(self, notas: dict[str, int]) -> None:
        self._notas = notas
        self.extraidas: list[str] = []

    def extrair(self, vagas: list[Vaga]) -> list[ExtracaoDaVaga]:
        self.extraidas.extend(vaga.id_externo for vaga in vagas)
        return [
            ExtracaoDaVaga(
                id_vaga=vaga.identidade(),
                area_da_vaga="computacao",
            )
            for vaga in vagas
        ]


class PontuadorFalso:
    def __init__(self, notas: dict[str, int]) -> None:
        self._notas = notas
        self.pontuadas: list[str] = []

    def __call__(
        self, vagas: list[Vaga], extracoes: dict[str, ExtracaoDaVaga], perfil: Perfil
    ) -> list[ResultadoMatch]:
        self.pontuadas.extend(vaga.id_externo for vaga in vagas)
        return [
            ResultadoMatch(
                vaga=vaga,
                nota=self._notas[vaga.id_externo],
                pontos_a_favor=[f"Ponto {vaga.id_externo}"],
            )
            for vaga in vagas
            if vaga.id_externo in self._notas and vaga.chave() in extracoes
        ]


class NotificadorFalso:
    def __init__(
        self,
        chats_com_erro: set[str] = frozenset(),
        chats_com_falha_temporaria: set[str] = frozenset(),
    ) -> None:
        self.textos: list[str] = []
        self.chats: list[str] = []
        self.perguntas: list[PerguntaDeFeedback] = []
        self._chats_com_erro = chats_com_erro
        self._chats_com_falha_temporaria = chats_com_falha_temporaria

    def enviar(self, chat_id: str, texto: str) -> None:
        self._recusar_se_preciso(chat_id)
        self.chats.append(chat_id)
        self.textos.append(texto)

    def enviar_pergunta(self, chat_id: str, pergunta: PerguntaDeFeedback) -> None:
        self._recusar_se_preciso(chat_id)
        self.perguntas.append(pergunta)
        self.enviar(chat_id, pergunta.texto)

    def _recusar_se_preciso(self, chat_id: str) -> None:
        if chat_id in self._chats_com_erro:
            raise DestinatarioRecusouAMensagem("Telegram respondeu HTTP 403: bot was blocked")
        if chat_id in self._chats_com_falha_temporaria:
            raise ErroDeNotificacao("Telegram respondeu HTTP 502: Bad Gateway")


class NotificadorQueFalhaNoMeio:
    def __init__(self, partes_entregues: int) -> None:
        self.partes_entregues = partes_entregues
        self.perguntas: list[PerguntaDeFeedback] = []
        self.textos: list[str] = []
        self.chats: list[str] = []

    def enviar(self, chat_id: str, texto: str) -> None:
        self.chats.append(chat_id)
        self.textos.append(texto)

    def enviar_pergunta(self, chat_id: str, pergunta: PerguntaDeFeedback) -> None:
        self.perguntas.append(pergunta)
        raise ErroDeNotificacao("Telegram respondeu HTTP 502: Bad Gateway", self.partes_entregues)


class RepositorioFalso(RepositorioEmMemoria):
    def __init__(
        self,
        usuarios: list[Usuario],
        guardadas: list[ResultadoMatch] = (),
        enviadas: set[tuple[str, str]] = frozenset(),
        falha_ao_gravar: bool = False,
        enviadas_recentes: list[Vaga] = (),
        recusas: RecusasDoUsuario | None = None,
    ) -> None:
        super().__init__(usuarios)
        self._guardadas = list(guardadas)
        self._enviadas = set(enviadas)
        self._enviadas_recentes = list(enviadas_recentes)
        self._recusas = recusas or RecusasDoUsuario()
        self._falha_ao_gravar = falha_ao_gravar
        self.avaliacoes_gravadas: list[tuple[UUID, list[str], str]] = []
        self.envios_gravados: list[tuple[UUID, list[str]]] = []
        self.falhas_por_usuario: dict[UUID, int] = {}
        self.pausados: list[UUID] = []
        self.avisos_de_silencio: list[UUID] = []
        self.travas: list[tuple[str, UUID]] = []
        self.carencias_aplicadas: list[int] = []
        self.prazos_de_cadastro_pendente: list[int] = []
        self.prazos_de_conta_nao_confirmada: list[int] = []
        self.extracoes_guardadas: dict[ChaveDaVaga, ExtracaoDaVaga] = {}
        self.tokens_gravados: list[UUID] = []
        self.gravacoes_de_extracao = 0
        self.atendimentos: list[UUID] = []

    def marcar_entregas_imediatas_atendidas(self, perfis: list[UUID]) -> None:
        self.atendimentos.extend(perfis)

    def extracoes_existentes(
        self, vagas: list[Vaga], modelo: str
    ) -> dict[ChaveDaVaga, ExtracaoDaVaga]:
        chaves = {vaga.chave() for vaga in vagas}
        return {
            chave: extracao
            for chave, extracao in self.extracoes_guardadas.items()
            if chave in chaves
        }

    def guardar_extracoes(self, extracoes: list[tuple[Vaga, ExtracaoDaVaga]], modelo: str) -> None:
        self.gravacoes_de_extracao += 1
        for vaga_extraida, extracao in extracoes:
            self.extracoes_guardadas[vaga_extraida.chave()] = extracao

    def ids_ja_enviadas(self, usuario: Usuario) -> set[tuple[str, str]]:
        return set(self._enviadas)

    def vagas_enviadas_recentemente(self, usuario: Usuario) -> list[Vaga]:
        return list(self._enviadas_recentes)

    def recusas_do_usuario(self, usuario: Usuario) -> RecusasDoUsuario:
        return self._recusas

    def travar_atendimento(self, usuario: Usuario) -> None:
        self.travas.append(("travar", usuario.id))

    def liberar_atendimento(self, usuario: Usuario) -> None:
        self.travas.append(("liberar", usuario.id))

    def guardar_avaliacoes(self, usuario, avaliadas, modelo) -> None:
        if self._falha_ao_gravar:
            raise ErroDeArmazenamento("banco caiu")
        self.avaliacoes_gravadas.append(
            (usuario.id, [resultado.vaga.id_externo for resultado in avaliadas], modelo)
        )

    def registrar_envios(self, usuario, enviadas) -> None:
        if self._falha_ao_gravar:
            raise ErroDeArmazenamento("banco caiu")
        self.falhas_por_usuario[usuario.id] = 0
        self.envios_gravados.append(
            (usuario.id, [item.resultado.vaga.id_externo for item in enviadas])
        )
        self.tokens_gravados.extend(item.token for item in enviadas)

    def registrar_falha_de_envio(self, usuario) -> int:
        if self._falha_ao_gravar:
            raise ErroDeArmazenamento("banco caiu")
        self.falhas_por_usuario[usuario.id] = self.falhas_por_usuario.get(usuario.id, 0) + 1
        return self.falhas_por_usuario[usuario.id]

    def zerar_falhas_de_envio(self, usuario) -> None:
        if self._falha_ao_gravar:
            raise ErroDeArmazenamento("banco caiu")
        if usuario.id in self.falhas_por_usuario:
            self.falhas_por_usuario[usuario.id] = 0

    def apagar_contas_excluidas(self, dias_de_carencia: int) -> int:
        self.carencias_aplicadas.append(dias_de_carencia)
        return 0

    def apagar_cadastros_pendentes(self, dias_de_prazo: int) -> int:
        self.prazos_de_cadastro_pendente.append(dias_de_prazo)
        return 0

    def apagar_contas_nao_confirmadas(self, dias_de_prazo: int) -> int:
        self.prazos_de_conta_nao_confirmada.append(dias_de_prazo)
        return 0

    def registrar_aviso_de_silencio(self, usuario) -> None:
        self.avisos_de_silencio.append(usuario.id)

    def pausar(self, usuario) -> None:
        self.pausados.append(usuario.id)


def parametros(
    quantidade: int = 7,
    nota_minima: int = 0,
    falhas_ate_pausar: int = 3,
    dias_de_silencio_ate_avisar: int = 7,
    url_de_rastreio: str = "",
    dias_ate_apagar_conta_excluida: int = 60,
) -> ParametrosDaExecucao:
    return ParametrosDaExecucao(
        modelo="modelo-teste",
        quantidade=quantidade,
        nota_minima=nota_minima,
        falhas_ate_pausar=falhas_ate_pausar,
        dias_de_silencio_ate_avisar=dias_de_silencio_ate_avisar,
        url_de_rastreio=url_de_rastreio,
        dias_ate_apagar_conta_excluida=dias_ate_apagar_conta_excluida,
    )


def usuario(
    id_usuario: UUID = ID_USUARIO,
    chat_id: str = "123",
    dias_sem_recomendacao: int | None = None,
    dias_desde_o_aviso: int | None = None,
) -> Usuario:
    return Usuario(
        id=id_usuario,
        perfil=perfil_exemplo(),
        chat_id=chat_id,
        sem_recomendacao_desde=(
            None
            if dias_sem_recomendacao is None
            else AGORA_DE_TESTE - timedelta(days=dias_sem_recomendacao)
        ),
        silencio_avisado_em=(
            None
            if dias_desde_o_aviso is None
            else AGORA_DE_TESTE - timedelta(days=dias_desde_o_aviso)
        ),
    )


def test_vaga_enriquecida_e_pontuada_com_a_descricao_completa():
    truncada = vaga(1).model_copy(update={"descricao_completa": False})
    notificador = NotificadorFalso()
    repositorio = RepositorioFalso([usuario()])

    def completar_descricoes(vagas: list[Vaga]) -> list[Vaga]:
        return [item.model_copy(update={"descricao_completa": True}) for item in vagas]

    resumo = executar(
        ColetorFalso([truncada]),
        ExtratorFalso({"1": 90}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
        enriquecer=completar_descricoes,
    )

    selecionadas = resumo.enviadas_por_usuario[ID_USUARIO]
    assert selecionadas[0].resultado.nota == 90
    assert selecionadas[0].resultado.avisos_objetivos == []


class ExtratorDeVagaDePython(ExtratorFalso):
    def __init__(self) -> None:
        super().__init__({})

    def extrair(self, vagas: list[Vaga]) -> list[ExtracaoDaVaga]:
        self.extraidas.extend(vaga.id_externo for vaga in vagas)
        return [extracao_de_vaga_de_python(vaga.identidade()) for vaga in vagas]


def extracao_de_vaga_de_python(id_vaga: str) -> ExtracaoDaVaga:
    return ExtracaoDaVaga(
        id_vaga=id_vaga,
        area_da_vaga="computacao",
        cursos_aceitos=["Engenharia de Software"],
        habilidades_obrigatorias=["Python"],
    )


def completar_descricoes(vagas: list[Vaga]) -> list[Vaga]:
    return [item.model_copy(update={"descricao_completa": True}) for item in vagas]


def rodar_no_dia(
    repositorio: RepositorioFalso,
    coletada: Vaga,
    extrator: ExtratorFalso,
    dia: int,
    enriquecer=manter_descricoes_como_estao,
) -> ResultadoMatch:
    resumo = executar(
        ColetorFalso([coletada]),
        extrator,
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE + timedelta(days=dia),
        enriquecer=enriquecer,
    )
    return resumo.enviadas_por_usuario[ID_USUARIO][0].resultado


def test_extracao_feita_sobre_a_descricao_cortada_segue_travada_quando_a_completa_chega():
    repositorio = RepositorioFalso([usuario()])
    cortada = vaga(1).model_copy(update={"descricao_completa": False})

    ontem = rodar_no_dia(repositorio, cortada, ExtratorDeVagaDePython(), dia=0)
    hoje = rodar_no_dia(
        repositorio,
        cortada,
        ExtratorQueNaoDevolveNada({}),
        dia=1,
        enriquecer=completar_descricoes,
    )

    assert ontem.nota == 60
    assert repositorio.extracoes_guardadas[("adzuna", "1")].descricao_completa is False
    assert hoje.nota == 60
    assert AVISO_DESCRICAO_INCOMPLETA in hoje.avisos_objetivos


def test_extracao_feita_sobre_a_descricao_completa_nao_trava_quando_a_de_hoje_vem_cortada():
    repositorio = RepositorioFalso([usuario()])
    completa = vaga(1)
    cortada_hoje = completa.model_copy(update={"descricao_completa": False})

    ontem = rodar_no_dia(repositorio, completa, ExtratorDeVagaDePython(), dia=0)
    hoje = rodar_no_dia(repositorio, cortada_hoje, ExtratorQueNaoDevolveNada({}), dia=1)

    assert ontem.nota == 100
    assert hoje.nota == 100
    assert hoje.avisos_objetivos == []


def test_vaga_extraida_sobre_a_descricao_cortada_volta_a_ia_uma_vez_quando_a_completa_chega():
    repositorio = RepositorioFalso([usuario()])
    cortada = vaga(1).model_copy(update={"descricao_completa": False})
    rodar_no_dia(repositorio, cortada, ExtratorDeVagaDePython(), dia=0)
    extrator_de_hoje = ExtratorDeVagaDePython()
    extrator_de_amanha = ExtratorDeVagaDePython()

    hoje = rodar_no_dia(
        repositorio, cortada, extrator_de_hoje, dia=1, enriquecer=completar_descricoes
    )
    amanha = rodar_no_dia(
        repositorio, cortada, extrator_de_amanha, dia=2, enriquecer=completar_descricoes
    )

    assert extrator_de_hoje.extraidas == ["1"]
    assert hoje.nota == 100
    assert hoje.avisos_objetivos == []
    assert repositorio.extracoes_guardadas[("adzuna", "1")].descricao_completa is True
    assert extrator_de_amanha.extraidas == []
    assert amanha.nota == 100


def test_vaga_que_nao_volta_da_ia_segue_com_a_extracao_cortada_sem_segurar_a_mensagem():
    repositorio = RepositorioFalso([usuario()])
    cortada = vaga(1).model_copy(update={"descricao_completa": False})
    rodar_no_dia(repositorio, cortada, ExtratorDeVagaDePython(), dia=0)
    extrator = ExtratorQueNaoDevolveNada({})
    notificador = NotificadorFalso()

    resumo = executar(
        ColetorFalso([cortada]),
        extrator,
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE + timedelta(days=1),
        enriquecer=completar_descricoes,
    )

    assert resumo.vagas_sem_extracao == 0
    assert resumo.vagas_extraidas_agora == 0
    assert [item.resultado.nota for item in resumo.enviadas_por_usuario[ID_USUARIO]] == [60]
    assert repositorio.extracoes_guardadas[("adzuna", "1")].descricao_completa is False


@pytest.mark.parametrize("completa_hoje", [True, False])
def test_extracao_sem_registro_ou_ja_completa_nao_volta_a_ia(completa_hoje):
    repositorio = RepositorioFalso([usuario()])
    repositorio.extracoes_guardadas[("adzuna", "1")] = extracao_de_vaga_de_python("adzuna:1")
    repositorio.extracoes_guardadas[("adzuna", "2")] = extracao_de_vaga_de_python(
        "adzuna:2"
    ).model_copy(update={"descricao_completa": True})
    extrator = ExtratorDeVagaDePython()

    executar(
        ColetorFalso(
            [
                vaga(numero).model_copy(update={"descricao_completa": completa_hoje})
                for numero in (1, 2)
            ]
        ),
        extrator,
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
    )

    assert extrator.extraidas == []


@pytest.mark.parametrize(("completa_hoje", "nota"), [(True, 100), (False, 60)])
def test_extracao_antiga_sem_registro_da_descricao_lida_segue_a_descricao_de_hoje(
    completa_hoje, nota
):
    repositorio = RepositorioFalso([usuario()])
    repositorio.extracoes_guardadas[("adzuna", "1")] = extracao_de_vaga_de_python("adzuna:1")
    coletada = vaga(1).model_copy(update={"descricao_completa": completa_hoje})

    resultado = rodar_no_dia(repositorio, coletada, ExtratorQueNaoDevolveNada({}), dia=0)

    assert resultado.nota == nota


def rodar(
    vagas: list[Vaga],
    notas: dict[str, int],
    quantidade: int = 7,
    nota_minima: int = 0,
    repositorio: RepositorioFalso | None = None,
    notificador: NotificadorFalso | None = None,
    falhas_ate_pausar: int = 3,
    agora: datetime = AGORA_DE_TESTE,
):
    notificador = notificador or NotificadorFalso()
    repositorio = repositorio or RepositorioFalso([usuario()])
    pontuador = PontuadorFalso(notas)
    resumo = executar(
        ColetorFalso(vagas),
        ExtratorFalso(notas),
        notificador,
        repositorio,
        parametros(
            quantidade=quantidade,
            nota_minima=nota_minima,
            falhas_ate_pausar=falhas_ate_pausar,
        ),
        agora,
        pontuador,
    )
    enviadas = resumo.enviadas_por_usuario.get(ID_USUARIO, [])
    return [item.resultado for item in enviadas], notificador, pontuador


def test_envia_vagas_ordenadas_por_nota():
    selecionadas, notificador, _ = rodar([vaga(1), vaga(2), vaga(3)], {"1": 40, "2": 90, "3": 70})

    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["2", "3", "1"]
    texto = notificador.textos[0]
    assert texto.index("Empresa 2") < texto.index("Empresa 3") < texto.index("Empresa 1")


def vaga_sem_descricao_completa(numero: int, empresa: str) -> Vaga:
    return vaga(numero).model_copy(update={"empresa": empresa, "descricao_completa": False})


def test_empate_na_trava_de_descricao_incompleta_favorece_a_maior_nota_antes_da_trava():
    jovem_valor = vaga_sem_descricao_completa(5880188747, "Jovem Valor")
    cocari = vaga_sem_descricao_completa(5880156883, "Cocari")
    vettore = vaga_sem_descricao_completa(5880176423, "Vettore")
    na_ordem_do_run = [jovem_valor, cocari, vettore]
    notas = {"5880188747": 61, "5880156883": 65, "5880176423": 81}

    duas_vagas, _, _ = rodar(na_ordem_do_run, notas, quantidade=2)
    todas, notificador, _ = rodar(na_ordem_do_run, notas)

    assert [resultado.vaga.empresa for resultado in duas_vagas] == ["Vettore", "Cocari"]
    assert [(resultado.vaga.empresa, resultado.nota) for resultado in todas] == [
        ("Vettore", 60),
        ("Cocari", 60),
        ("Jovem Valor", 60),
    ]
    texto = notificador.textos[0]
    assert texto.index("Vettore") < texto.index("Cocari") < texto.index("Jovem Valor")


def test_vaga_presa_na_trava_fica_atras_de_vaga_completa_com_nota_final_maior():
    vettore = vaga_sem_descricao_completa(5880176423, "Vettore")
    completa_de_61 = vaga(61).model_copy(update={"empresa": "Completa de 61"})
    completa_de_70 = vaga(70).model_copy(update={"empresa": "Completa de 70"})
    na_ordem_desfavoravel = [vettore, completa_de_61, completa_de_70]
    notas = {"5880176423": 81, "61": 61, "70": 70}

    duas_vagas, _, _ = rodar(na_ordem_desfavoravel, notas, quantidade=2)
    todas, notificador, _ = rodar(na_ordem_desfavoravel, notas)

    assert [resultado.vaga.empresa for resultado in duas_vagas] == [
        "Completa de 70",
        "Completa de 61",
    ]
    assert [(resultado.vaga.empresa, resultado.nota) for resultado in todas] == [
        ("Completa de 70", 70),
        ("Completa de 61", 61),
        ("Vettore", 60),
    ]
    texto = notificador.textos[0]
    assert texto.index("Completa de 70") < texto.index("Completa de 61") < texto.index("Vettore")


def test_empate_sem_trava_mantem_a_ordem_em_que_as_vagas_chegaram():
    for ordem in ([1, 2, 3], [3, 1, 2]):
        selecionadas, _, _ = rodar([vaga(numero) for numero in ordem], {"1": 70, "2": 70, "3": 70})

        assert [resultado.vaga.id_externo for resultado in selecionadas] == [
            str(numero) for numero in ordem
        ]


def test_nao_envia_se_conta_sai_durante_a_coleta():
    repositorio = RepositorioFalso([usuario()])
    notificador = NotificadorFalso()

    class ColetorComSaida(ColetorFalso):
        def coletar(self):
            repositorio._usuarios.clear()
            return super().coletar()

    executar(
        ColetorComSaida([vaga(1)]),
        ExtratorFalso({"1": 90}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )
    assert not notificador.textos
    assert not notificador.perguntas
    assert not repositorio.avaliacoes_gravadas
    assert not repositorio.envios_gravados


def test_nao_envia_para_chat_trocado_durante_a_avaliacao():
    class RepositorioComNovoChat(RepositorioFalso):
        def guardar_avaliacoes(self, usuario, avaliadas, modelo):
            super().guardar_avaliacoes(usuario, avaliadas, modelo)
            self._usuarios = [usuario.model_copy(update={"chat_id": "outro"})]

    repositorio = RepositorioComNovoChat([usuario()])
    selecionadas, notificador, _ = rodar([vaga(1)], {"1": 90}, repositorio=repositorio)
    assert not selecionadas
    assert not notificador.textos
    assert not repositorio.envios_gravados


def test_falha_na_revalidacao_impede_tambem_aviso_sem_vagas():
    class RepositorioIndisponivel(RepositorioFalso):
        def pode_entregar(self, usuario):
            raise ErroDeArmazenamento("banco indisponível")

    _, notificador, _ = rodar([], {}, repositorio=RepositorioIndisponivel([usuario()]))
    assert not notificador.textos
    assert not notificador.perguntas


def test_corta_na_quantidade_configurada():
    selecionadas, notificador, _ = rodar(
        [vaga(1), vaga(2), vaga(3)], {"1": 40, "2": 90, "3": 70}, quantidade=2
    )

    assert [resultado.nota for resultado in selecionadas] == [90, 70]
    assert "Empresa 1" not in notificador.textos[0]


def test_vaga_abaixo_da_nota_minima_fica_fora_da_mensagem():
    selecionadas, notificador, _ = rodar(
        [vaga(1), vaga(2), vaga(3)], {"1": 35, "2": 90, "3": 60}, nota_minima=60
    )

    assert [resultado.nota for resultado in selecionadas] == [90, 60]
    assert "Empresa 1" not in notificador.textos[0]


def test_todas_abaixo_da_nota_minima_avisam_que_a_busca_continua():
    selecionadas, notificador, _ = rodar([vaga(1), vaga(2)], {"1": 35, "2": 20}, nota_minima=60)

    assert selecionadas == []
    assert "Nenhuma vaga nova compatível" in notificador.textos[0]
    assert "volta a procurar amanhã" in notificador.textos[0]


def test_vaga_sem_resultado_do_pontuador_fica_fora_da_mensagem():
    selecionadas, notificador, _ = rodar([vaga(1), vaga(2)], {"2": 60})

    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["2"]
    assert "Empresa 1" not in notificador.textos[0]


def test_aplica_o_prefiltro_antes_de_avaliar():
    selecionadas, _, _ = rodar(
        [vaga(1), vaga(2, titulo="Desenvolvedor Sênior Python")], {"1": 50, "2": 99}
    )

    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["1"]


def test_resumo_conta_os_descartes_do_prefiltro_por_motivo_em_cada_perfil():
    repositorio = RepositorioFalso([usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")])
    vagas = [vaga(1), vaga(2, titulo="Estágio Python Pleno"), vaga(3, titulo="Analista de Dados")]

    resumo = executar(
        ColetorFalso(vagas),
        ExtratorFalso({"1": 70}),
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 70}),
    )

    assert resumo.pares_do_prefiltro == 6
    assert resumo.descartes_do_prefiltro == {"exige_senioridade": 2, "nao_e_estagio": 2}


def test_mesma_vaga_em_duas_fontes_e_avaliada_e_enviada_uma_vez():
    da_adzuna = vaga(1)
    da_gupy = vaga(2).model_copy(update={"fonte": "gupy", "empresa": "Empresa 1"})

    selecionadas, notificador, pontuador = rodar([da_adzuna, da_gupy], {"1": 80, "2": 80})

    assert pontuador.pontuadas == ["1"]
    assert len(selecionadas) == 1
    assert notificador.textos[0].count("Empresa 1") == 1


def test_sem_vagas_avisa_que_a_busca_continua_amanha():
    selecionadas, notificador, _ = rodar([], {})

    assert selecionadas == []
    assert "volta a procurar amanhã" in notificador.textos[0]


def test_envia_para_cada_usuario_com_o_proprio_perfil():
    presencial = perfil_exemplo().model_copy(
        update={"modalidade": Modalidade.PRESENCIAL, "cidade": "São Paulo, SP"}
    )
    repositorio = RepositorioFalso(
        [usuario(), Usuario(id=ID_OUTRO_USUARIO, perfil=presencial, chat_id="456")]
    )
    notificador = NotificadorFalso()

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 70}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 70}),
    )

    assert notificador.chats == ["123", "456"]
    assert "Nenhuma vaga nova compatível" in notificador.textos[1]
    assert [item.resultado.nota for item in resumo.enviadas_por_usuario[ID_USUARIO]] == [70]
    assert ID_OUTRO_USUARIO not in resumo.enviadas_por_usuario
    assert resumo.usuarios == 2
    assert resumo.atendidos() == 1
    assert resumo.vagas_enviadas() == 1


def test_erro_no_telegram_de_um_usuario_nao_bloqueia_os_outros():
    repositorio = RepositorioFalso([usuario(chat_id="bloqueado"), usuario(ID_OUTRO_USUARIO)])
    notificador = NotificadorFalso(chats_com_erro={"bloqueado"})

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 70}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 70}),
    )

    assert notificador.chats == ["123"]
    assert list(resumo.enviadas_por_usuario) == [ID_OUTRO_USUARIO]
    assert [registro[0] for registro in repositorio.envios_gravados] == [ID_OUTRO_USUARIO]


def test_vaga_marcada_como_ja_vista_bloqueia_os_sosias():
    descricao = (
        "Dar apoio ao time de desenvolvimento nas rotinas do site, com estudo de "
        "requisitos, ajustes de paginas, testes manuais, correcao de defeitos simples "
        "e acompanhamento das entregas semanais junto ao coordenador da area."
    )
    recusada = vaga(1).model_copy(update={"descricao": descricao})
    sosia = vaga(2).model_copy(
        update={"titulo": recusada.titulo + " - Vaga", "descricao": descricao}
    )
    repositorio = RepositorioFalso(
        [usuario()], recusas=RecusasDoUsuario(vagas_que_nao_voltam=[recusada])
    )

    selecionadas, _, _ = rodar([sosia], {"2": 90}, repositorio=repositorio)

    assert selecionadas == []


def test_areas_recusadas_chegam_ao_pontuador():
    capturados = []

    def pontuador_espiao(vagas, extracoes, perfil):
        capturados.append(perfil.areas_recusadas)
        return []

    repositorio = RepositorioFalso(
        [usuario()], recusas=RecusasDoUsuario(areas=[AreaDeInteresse.DADOS_IA])
    )
    executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        pontuador_espiao,
    )

    assert capturados == [[AreaDeInteresse.DADOS_IA]]


def test_republicacao_de_vaga_ja_enviada_em_outro_dia_nao_e_reenviada():
    descricao = (
        "Dar apoio ao time de desenvolvimento nas rotinas do site, com estudo de "
        "requisitos, ajustes de paginas, testes manuais, correcao de defeitos simples "
        "e acompanhamento das entregas semanais junto ao coordenador da area."
    )
    enviada = vaga(1).model_copy(update={"descricao": descricao})
    republicada = vaga(2).model_copy(
        update={"titulo": enviada.titulo + " - Vaga", "descricao": descricao}
    )
    repositorio = RepositorioFalso([usuario()], enviadas_recentes=[enviada])

    selecionadas, notificador, _ = rodar([republicada], {"2": 90}, repositorio=repositorio)

    assert selecionadas == []


def test_vaga_ja_enviada_nao_e_reavaliada_nem_repetida():
    repositorio = RepositorioFalso([usuario()], enviadas={("adzuna", "1")})

    selecionadas, notificador, pontuador = rodar(
        [vaga(1), vaga(2)], {"1": 90, "2": 60}, repositorio=repositorio
    )

    assert pontuador.pontuadas == ["2"]
    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["2"]
    assert "Empresa 1" not in notificador.textos[0]


def test_atendimento_trava_o_perfil_e_libera_mesmo_com_falha_no_envio():
    notificador = NotificadorFalso(chats_com_erro={"123"})
    repositorio = RepositorioFalso([usuario()])

    executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )

    assert repositorio.travas == [("travar", ID_USUARIO), ("liberar", ID_USUARIO)]


def test_apenas_o_perfil_informado_e_atendido():
    primeiro = usuario()
    segundo = usuario(id_usuario=UUID(int=2), chat_id="456")
    notificador = NotificadorFalso()
    repositorio = RepositorioFalso([primeiro, segundo])

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
        apenas_o_perfil=segundo.id,
    )

    assert set(resumo.enviadas_por_usuario) == {segundo.id}
    assert notificador.chats == ["456"]


def test_perfil_inexistente_nao_atende_ninguem():
    notificador = NotificadorFalso()
    repositorio = RepositorioFalso([usuario()])

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
        apenas_o_perfil=UUID(int=99),
    )

    assert resumo.enviadas_por_usuario == {}
    assert notificador.chats == []


def test_avaliacao_toda_bloqueada_nao_manda_mensagem_enganosa():
    selecionadas, notificador, _ = rodar([vaga(1), vaga(2)], {})

    assert selecionadas == []
    assert notificador.textos == []


def test_nota_antiga_e_recalculada_antes_da_selecao():
    guardada = ResultadoMatch(vaga=vaga(1), nota=95, pontos_a_favor=["Guardado"])
    repositorio = RepositorioFalso([usuario()], guardadas=[guardada])

    selecionadas, _, pontuador = rodar(
        [vaga(1), vaga(2)], {"1": 10, "2": 60}, nota_minima=40, repositorio=repositorio
    )

    assert pontuador.pontuadas == ["1", "2"]
    assert [resultado.nota for resultado in selecionadas] == [60]
    assert repositorio.avaliacoes_gravadas == [(ID_USUARIO, ["1", "2"], "modelo-teste")]
    assert repositorio.envios_gravados == [(ID_USUARIO, ["2"])]


def test_nota_antiga_nao_substitui_extracao_indisponivel():
    guardada = ResultadoMatch(vaga=vaga(1), nota=95)
    repositorio = RepositorioFalso([usuario()], guardadas=[guardada])

    selecionadas, notificador, pontuador = rodar([vaga(1)], {}, repositorio=repositorio)

    assert pontuador.pontuadas == ["1"]
    assert selecionadas == []
    assert notificador.textos == []


def test_avaliacao_e_gravada_mesmo_quando_o_telegram_falha():
    repositorio = RepositorioFalso([usuario(chat_id="bloqueado")])
    notificador = NotificadorFalso(chats_com_erro={"bloqueado"})

    rodar([vaga(1)], {"1": 70}, repositorio=repositorio, notificador=notificador)

    assert repositorio.avaliacoes_gravadas == [(ID_USUARIO, ["1"], "modelo-teste")]
    assert repositorio.envios_gravados == []


def test_falhas_seguidas_de_envio_pausam_o_perfil():
    repositorio = RepositorioFalso([usuario(chat_id="bloqueado")])
    notificador = NotificadorFalso(chats_com_erro={"bloqueado"})

    for dia in range(3):
        rodar(
            [vaga(1)],
            {"1": 70},
            repositorio=repositorio,
            notificador=notificador,
            falhas_ate_pausar=3,
            agora=AGORA_DE_TESTE + timedelta(days=dia),
        )

    assert repositorio.falhas_por_usuario == {ID_USUARIO: 3}
    assert repositorio.pausados == [ID_USUARIO]


def resumo_com_o_chat_recusando(
    repositorio: RepositorioFalso, nota: int, dia: int = 0, falhas_ate_pausar: int = 3
) -> ResumoDaExecucao:
    return executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": nota}),
        NotificadorFalso(chats_com_erro={"123"}),
        repositorio,
        parametros(nota_minima=40, falhas_ate_pausar=falhas_ate_pausar),
        AGORA_DE_TESTE + timedelta(days=dia),
        PontuadorFalso({"1": nota}),
    )


@pytest.mark.parametrize("nota", [90, 10], ids=["com-vagas", "sem-vagas"])
def test_resumo_nomeia_quem_recusou_a_mensagem_do_dia(nota: int):
    repositorio = RepositorioFalso([usuario(), usuario(ID_OUTRO_USUARIO, "456")])

    resumo = resumo_com_o_chat_recusando(repositorio, nota)

    assert resumo.usuarios_que_recusaram_a_mensagem == [ID_USUARIO]
    assert resumo.usuarios_pausados_por_recusa == []
    assert resumo.usuarios_sem_mensagem_por_falha == 0


def test_resumo_nomeia_quem_foi_pausado_pela_recusa_que_completa_o_limite():
    repositorio = RepositorioFalso([usuario()])

    primeiro, segundo, terceiro = (
        resumo_com_o_chat_recusando(repositorio, 90, dia) for dia in range(3)
    )

    assert primeiro.usuarios_pausados_por_recusa == []
    assert segundo.usuarios_pausados_por_recusa == []
    assert terceiro.usuarios_que_recusaram_a_mensagem == [ID_USUARIO]
    assert terceiro.usuarios_pausados_por_recusa == [ID_USUARIO]


def test_recusa_que_o_banco_nao_conta_aparece_no_resumo_sem_pausa():
    repositorio = RepositorioFalso([usuario()], falha_ao_gravar=True)

    resumo = resumo_com_o_chat_recusando(repositorio, 90, falhas_ate_pausar=1)

    assert resumo.usuarios_que_recusaram_a_mensagem == [ID_USUARIO]
    assert resumo.usuarios_pausados_por_recusa == []


def test_falha_temporaria_do_telegram_nao_entra_no_resumo_como_recusa():
    repositorio = RepositorioFalso([usuario()])

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        NotificadorFalso(chats_com_falha_temporaria={"123"}),
        repositorio,
        parametros(nota_minima=40),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )

    assert resumo.usuarios_que_recusaram_a_mensagem == []
    assert resumo.usuarios_sem_mensagem_por_falha == 1


def test_envio_bem_sucedido_zera_as_falhas_acumuladas():
    repositorio = RepositorioFalso([usuario()])
    repositorio.falhas_por_usuario[ID_USUARIO] = 2

    rodar([vaga(1)], {"1": 70}, repositorio=repositorio)

    assert repositorio.falhas_por_usuario == {ID_USUARIO: 0}
    assert repositorio.pausados == []


def test_mensagem_sem_vagas_entregue_zera_as_falhas_acumuladas():
    repositorio = RepositorioFalso([usuario()])
    repositorio.falhas_por_usuario[ID_USUARIO] = 2

    _, notificador, _ = rodar([vaga(1)], {"1": 10}, nota_minima=40, repositorio=repositorio)

    assert len(notificador.textos) == 1
    assert repositorio.falhas_por_usuario == {ID_USUARIO: 0}
    assert repositorio.pausados == []


def test_recusas_separadas_por_mensagens_sem_vagas_entregues_nao_pausam_o_perfil():
    repositorio = RepositorioFalso([usuario()])
    recusa_em_cada_dia = [True, True, False, False, True]

    for dia, recusa in enumerate(recusa_em_cada_dia):
        rodar(
            [vaga(dia + 1)],
            {str(dia + 1): 10},
            nota_minima=40,
            repositorio=repositorio,
            notificador=NotificadorFalso(chats_com_erro={"123"} if recusa else frozenset()),
            falhas_ate_pausar=3,
            agora=AGORA_DE_TESTE + timedelta(days=dia),
        )

    assert repositorio.falhas_por_usuario == {ID_USUARIO: 1}
    assert repositorio.pausados == []


def test_falha_ao_zerar_as_falhas_vira_aviso_e_a_mensagem_sem_vagas_conta_como_entregue(
    caplog: pytest.LogCaptureFixture,
):
    repositorio = RepositorioFalso([usuario()], falha_ao_gravar=True)

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 10}),
        NotificadorFalso(),
        repositorio,
        parametros(nota_minima=40),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 10}),
    )

    assert resumo.usuarios_com_mensagem == 1
    assert resumo.usuarios_sem_mensagem_por_falha == 0
    assert "as falhas de envio não foram zeradas" in caplog.text


def test_falha_ao_gravar_nao_derruba_o_envio():
    repositorio = RepositorioFalso([usuario()], falha_ao_gravar=True)

    selecionadas, notificador, _ = rodar([vaga(1)], {"1": 70}, repositorio=repositorio)

    assert len(notificador.textos) == 1
    assert [resultado.nota for resultado in selecionadas] == [70]


def test_silencio_prolongado_acrescenta_a_sugestao_a_mensagem_do_dia():
    repositorio = RepositorioFalso([usuario(dias_sem_recomendacao=8)])

    selecionadas, notificador, _ = rodar([], {}, repositorio=repositorio)

    assert selecionadas == []
    assert "volta a procurar amanhã" in notificador.textos[0]
    assert "Já são 8 dias sem nenhuma recomendação" in notificador.textos[0]
    assert "remoto ou híbrido" in notificador.textos[0]
    assert repositorio.avisos_de_silencio == [ID_USUARIO]


def test_sugestao_por_silencio_nao_se_repete_todo_dia():
    repositorio = RepositorioFalso([usuario(dias_sem_recomendacao=20, dias_desde_o_aviso=2)])

    _, notificador, _ = rodar([], {}, repositorio=repositorio)

    assert "volta a procurar amanhã" in notificador.textos[0]
    assert "sem nenhuma recomendação" not in notificador.textos[0]
    assert repositorio.avisos_de_silencio == []


def test_usuario_recente_recebe_a_mensagem_do_dia_sem_a_sugestao():
    repositorio = RepositorioFalso([usuario(dias_sem_recomendacao=2)])

    _, notificador, _ = rodar([], {}, repositorio=repositorio)

    assert "volta a procurar amanhã" in notificador.textos[0]
    assert "sem nenhuma recomendação" not in notificador.textos[0]
    assert repositorio.avisos_de_silencio == []


def executar_com(repositorio: RepositorioFalso, vagas: list[Vaga], notas: dict[str, int]):
    extrator = ExtratorFalso(notas)
    executar(
        ColetorFalso(vagas),
        extrator,
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso(notas),
    )
    return extrator


def test_dobrar_os_usuarios_nao_dobra_as_vagas_extraidas():
    vagas = [vaga(1), vaga(2), vaga(3)]
    notas = {"1": 70, "2": 80, "3": 90}

    um = executar_com(RepositorioFalso([usuario()]), vagas, notas)
    dois = executar_com(
        RepositorioFalso([usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")]), vagas, notas
    )

    assert um.extraidas == ["1", "2", "3"]
    assert dois.extraidas == um.extraidas


def test_extracao_ja_guardada_nao_volta_ao_extrator():
    repositorio = RepositorioFalso([usuario()])
    repositorio.extracoes_guardadas[("adzuna", "1")] = ExtracaoDaVaga(
        id_vaga="adzuna:1", area_da_vaga="computacao"
    )

    extrator = executar_com(repositorio, [vaga(1), vaga(2)], {"1": 70, "2": 80})

    assert extrator.extraidas == ["2"]


def test_extracao_nova_e_gravada_uma_vez_por_vaga():
    repositorio = RepositorioFalso([usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")])

    executar_com(repositorio, [vaga(1), vaga(2)], {"1": 70, "2": 80})

    assert sorted(repositorio.extracoes_guardadas) == [("adzuna", "1"), ("adzuna", "2")]
    assert repositorio.gravacoes_de_extracao == 1


def test_vaga_reprovada_no_prefiltro_de_todos_os_perfis_nao_e_extraida():
    fora_da_area = vaga(2, titulo="Estágio em Marketing Digital")

    extrator = executar_com(RepositorioFalso([usuario()]), [vaga(1), fora_da_area], {"1": 70})

    assert extrator.extraidas == ["1"]


def test_candidatas_de_varios_perfis_sao_intercaladas_para_o_prazo_repartir_o_corte():
    direito = usuario(ID_OUTRO_USUARIO, chat_id="456").model_copy(
        update={"perfil": perfil_exemplo().model_copy(update={"curso": "Direito"})}
    )
    computacao = [vaga(numero) for numero in (1, 2, 3)]
    juridicas = [vaga(numero, titulo="Estágio em Direito") for numero in (4, 5)]

    candidatas = candidatas_de_algum_perfil(
        computacao + juridicas, [usuario(), direito], RepositorioFalso([usuario(), direito])
    )

    assert [item.id_externo for item in candidatas] == ["1", "4", "2", "5", "3"]


def test_link_da_mensagem_usa_o_token_gravado_no_envio():
    repositorio = RepositorioFalso([usuario()])
    notificador = NotificadorFalso()

    executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 70}),
        notificador,
        repositorio,
        parametros(url_de_rastreio=URL_DE_RASTREIO),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 70}),
    )

    assert len(repositorio.tokens_gravados) == 1
    assert f"{URL_DE_RASTREIO}?t={repositorio.tokens_gravados[0]}" in notificador.textos[0]


def test_cada_usuario_recebe_um_token_diferente_para_a_mesma_vaga():
    repositorio = RepositorioFalso([usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")])

    executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 70}),
        NotificadorFalso(),
        repositorio,
        parametros(url_de_rastreio=URL_DE_RASTREIO),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 70}),
    )

    assert len(set(repositorio.tokens_gravados)) == 2


def test_a_execucao_apaga_as_contas_que_venceram_a_carencia():
    repositorio = RepositorioFalso([usuario()])

    executar_com(repositorio, [vaga(1)], {"1": 70})

    assert repositorio.carencias_aplicadas == [60]


def test_a_execucao_apaga_cadastros_e_contas_que_nao_confirmaram_o_email_no_prazo():
    repositorio = RepositorioFalso([usuario()])

    executar_com(repositorio, [vaga(1)], {"1": 70})

    assert repositorio.prazos_de_cadastro_pendente == [2]
    assert repositorio.prazos_de_conta_nao_confirmada == [30]


def test_falha_ao_apagar_cadastros_nao_confirmados_nao_impede_a_entrega(
    caplog: pytest.LogCaptureFixture,
):
    class RepositorioQueNaoApaga(RepositorioFalso):
        def apagar_cadastros_pendentes(self, dias_de_prazo: int) -> int:
            raise ErroDeArmazenamento("banco caiu")

    repositorio = RepositorioQueNaoApaga([usuario()])

    executar_com(repositorio, [vaga(1)], {"1": 70})

    assert repositorio.envios_gravados == [(ID_USUARIO, ["1"])]
    assert "cadastros não confirmados não foram apagados" in caplog.text


def test_resumo_conta_falha_de_revalidacao_sem_interromper_outros_usuarios():
    class RepositorioComFalhaParcial(RepositorioFalso):
        def pode_entregar(self, destinatario):
            if destinatario.id == ID_USUARIO:
                raise ErroDeArmazenamento("indisponível")
            return super().pode_entregar(destinatario)

    repositorio = RepositorioComFalhaParcial([usuario(), usuario(ID_OUTRO_USUARIO, "456")])
    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )
    assert resumo.usuarios_com_falha_de_revalidacao == 1
    assert resumo.usuarios_sem_entrega_por_falha_de_revalidacao == 1
    assert resumo.atendidos() == 1
    assert ID_OUTRO_USUARIO in resumo.enviadas_por_usuario
    assert resumo.usuarios_sem_mensagem_por_falha == 1
    assert not resumo.ninguem_foi_atendido_por_falha()


def executar_para(
    repositorio: RepositorioFalso,
    notificador,
    notas: dict[str, int] | None = None,
    coleta_incompleta=coleta_completa,
):
    notas = {"1": 90} if notas is None else notas
    return executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso(notas),
        notificador,
        repositorio,
        parametros(nota_minima=40),
        AGORA_DE_TESTE,
        PontuadorFalso(notas),
        coleta_incompleta=coleta_incompleta,
    )


def test_resumo_separa_quem_recebeu_mensagem_de_quem_ficou_sem_por_falha():
    repositorio = RepositorioFalso([usuario(chat_id="fora do ar"), usuario(ID_OUTRO_USUARIO)])
    notificador = NotificadorFalso(chats_com_falha_temporaria={"fora do ar"})

    resumo = executar_para(repositorio, notificador)

    assert resumo.usuarios_com_mensagem == 1
    assert resumo.usuarios_sem_mensagem_por_falha == 1
    assert not resumo.ninguem_foi_atendido_por_falha()


def test_telegram_que_recusa_todo_envio_deixa_a_execucao_sem_ninguem_atendido():
    repositorio = RepositorioFalso([usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")])
    notificador = NotificadorFalso(chats_com_falha_temporaria={"123", "456"})

    resumo = executar_para(repositorio, notificador)

    assert resumo.usuarios_com_mensagem == 0
    assert resumo.usuarios_sem_mensagem_por_falha == 2
    assert resumo.ninguem_foi_atendido_por_falha()


def test_dia_sem_vaga_compativel_para_todos_nao_e_falha_da_execucao():
    repositorio = RepositorioFalso([usuario()])

    resumo = executar_para(repositorio, NotificadorFalso(), notas={"1": 10})

    assert resumo.atendidos() == 0
    assert resumo.usuarios_com_mensagem == 1
    assert not resumo.ninguem_foi_atendido_por_falha()


def test_execucao_sem_usuarios_ativos_nao_e_falha():
    resumo = executar_para(RepositorioFalso([]), NotificadorFalso())

    assert resumo.usuarios == 0
    assert not resumo.ninguem_foi_atendido_por_falha()


def test_destinatario_que_bloqueou_o_bot_nao_faz_a_execucao_falhar():
    repositorio = RepositorioFalso([usuario(chat_id="bloqueado")])
    notificador = NotificadorFalso(chats_com_erro={"bloqueado"})

    resumo = executar_para(repositorio, notificador)

    assert resumo.usuarios_sem_mensagem_por_falha == 0
    assert not resumo.ninguem_foi_atendido_por_falha()


def test_mensagem_segurada_pela_coleta_incompleta_nao_e_falha_da_execucao():
    repositorio = RepositorioFalso([usuario()])

    resumo = executar_para(
        repositorio, NotificadorFalso(), notas={"1": 10}, coleta_incompleta=coleta_incompleta
    )

    assert resumo.usuarios_com_mensagem == 0
    assert resumo.usuarios_sem_mensagem_por_falha == 0
    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 1
    assert resumo.mensagens_seguradas_por_falta_de_extracao == 0
    assert not resumo.ninguem_foi_atendido_por_falha()


def test_falha_de_verdade_ao_lado_de_mensagem_segurada_ainda_e_falha_da_execucao():
    class RepositorioQueNaoLibera(RepositorioFalso):
        def travar_atendimento(self, destinatario: Usuario) -> None:
            if destinatario.id == ID_OUTRO_USUARIO:
                raise ErroDeArmazenamento("banco caiu")

    repositorio = RepositorioQueNaoLibera([usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")])

    resumo = executar_para(
        repositorio, NotificadorFalso(), notas={"1": 10}, coleta_incompleta=coleta_incompleta
    )

    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 1
    assert resumo.usuarios_sem_mensagem_por_falha == 1
    assert resumo.ninguem_foi_atendido_por_falha()


def test_resumo_diz_qual_limpeza_de_contas_falhou():
    class RepositorioQueNaoApaga(RepositorioFalso):
        def apagar_contas_excluidas(self, dias_de_carencia: int) -> int:
            raise ErroDeArmazenamento("banco caiu na carência")

        def apagar_cadastros_pendentes(self, dias_de_prazo: int) -> int:
            raise ErroDeArmazenamento("banco caiu no cadastro pendente")

    resumo = executar_para(RepositorioQueNaoApaga([usuario()]), NotificadorFalso())

    assert resumo.falhas_de_limpeza == [
        "contas excluídas: banco caiu na carência",
        "cadastros não confirmados: banco caiu no cadastro pendente",
    ]


def test_resumo_conta_os_envios_que_nao_foram_gravados_mas_a_mensagem_chegou():
    repositorio = RepositorioFalso([usuario()], falha_ao_gravar=True)

    resumo = executar_para(repositorio, NotificadorFalso())

    assert resumo.usuarios_com_envio_nao_gravado == 1
    assert resumo.usuarios_com_mensagem == 1
    assert not resumo.ninguem_foi_atendido_por_falha()


def test_mensagem_segurada_por_falta_de_extracao_nao_e_falha_da_execucao():
    repositorio = RepositorioFalso([usuario(dias_sem_recomendacao=1)])

    resumo = rodar_com_vaga_que_nunca_e_extraida(repositorio, NotificadorFalso(), AGORA_DE_TESTE)

    assert resumo.mensagens_seguradas_por_falta_de_extracao == 1
    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 0
    assert resumo.usuarios_sem_mensagem_por_falha == 0
    assert not resumo.ninguem_foi_atendido_por_falha()


def test_falha_ao_travar_o_atendimento_deixa_o_usuario_sem_mensagem_por_falha():
    class RepositorioQueNaoTrava(RepositorioFalso):
        def travar_atendimento(self, destinatario: Usuario) -> None:
            raise ErroDeArmazenamento("banco caiu")

    resumo = executar_para(RepositorioQueNaoTrava([usuario()]), NotificadorFalso())

    assert resumo.usuarios_sem_mensagem_por_falha == 1
    assert resumo.ninguem_foi_atendido_por_falha()


class RepositorioComErroInesperado(RepositorioFalso):
    def __init__(self, usuarios: list[Usuario], erro: BaseException) -> None:
        super().__init__(usuarios)
        self._erro = erro

    def recusas_do_usuario(self, destinatario: Usuario) -> RecusasDoUsuario:
        if destinatario.id == ID_USUARIO:
            raise self._erro
        return super().recusas_do_usuario(destinatario)


def executar_com_erro_inesperado(repositorio: RepositorioFalso) -> ResumoDaExecucao:
    return executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )


def test_erro_inesperado_de_um_usuario_nao_tira_a_mensagem_dos_demais(
    caplog: pytest.LogCaptureFixture,
):
    repositorio = RepositorioComErroInesperado(
        [usuario(), usuario(ID_OUTRO_USUARIO, "456")],
        AttributeError("'str' object has no attribute 'get'"),
    )

    resumo = executar_com_erro_inesperado(repositorio)

    assert ID_USUARIO not in resumo.enviadas_por_usuario
    assert resumo.enviadas_por_usuario[ID_OUTRO_USUARIO][0].resultado.nota == 90
    assert resumo.usuarios_sem_entrega_por_erro_inesperado == 1
    assert ("liberar", ID_USUARIO) in repositorio.travas
    assert "AttributeError" in caplog.text


def test_interrupcao_do_usuario_continua_derrubando_a_execucao():
    repositorio = RepositorioComErroInesperado([usuario()], KeyboardInterrupt())

    with pytest.raises(KeyboardInterrupt):
        executar_com_erro_inesperado(repositorio)


def test_feedback_chega_na_propria_mensagem_das_vagas():
    _, notificador, _ = rodar([vaga(1)], {"1": 90})
    assert len(notificador.textos) == 1
    assert "Empresa 1" in notificador.perguntas[0].texto
    assert notificador.perguntas[0].texto.endswith("Deixe seu feedback 👇")
    assert notificador.perguntas[0].linhas_de_botoes[0][0].dados.startswith("feedback:")


def test_recusa_em_subarea_escolhida_no_cadastro_nao_vira_area_recusada():
    capturados = []

    def pontuador_espiao(vagas, extracoes, perfil):
        capturados.append(list(perfil.areas_recusadas))
        return []

    interessado = usuario()
    interessado = interessado.model_copy(
        update={
            "perfil": interessado.perfil.model_copy(
                update={"areas_de_interesse": [AreaDeInteresse.DADOS_IA]}
            )
        }
    )
    repositorio = RepositorioFalso(
        [interessado],
        recusas=RecusasDoUsuario(areas=[AreaDeInteresse.DADOS_IA, AreaDeInteresse.SUPORTE_TECNICO]),
    )
    executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        pontuador_espiao,
    )

    assert capturados == [[AreaDeInteresse.SUPORTE_TECNICO]]


class ExtratorQueNaoDevolveNada(ExtratorFalso):
    def extrair(self, vagas: list[Vaga]) -> list[ExtracaoDaVaga]:
        return []


class RepositorioQueNaoGravaExtracoes(RepositorioFalso):
    def guardar_extracoes(self, extracoes: list[tuple[Vaga, ExtracaoDaVaga]], modelo: str) -> None:
        raise ErroDeArmazenamento("banco indisponível")


def test_resumo_conta_vagas_que_ficaram_sem_extracao():
    resumo = executar(
        ColetorFalso([vaga(1), vaga(2)]),
        ExtratorQueNaoDevolveNada({}),
        NotificadorFalso(),
        RepositorioFalso([usuario()]),
        parametros(),
        AGORA_DE_TESTE,
    )

    assert resumo.vagas_sem_extracao == 2
    assert resumo.vagas_extraidas_agora == 0
    assert resumo.extracoes_nao_gravadas == 0


def test_resumo_conta_extracoes_que_nao_foram_gravadas_mas_entrega_mesmo_assim():
    notificador = NotificadorFalso()
    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        notificador,
        RepositorioQueNaoGravaExtracoes([usuario()]),
        parametros(),
        AGORA_DE_TESTE,
    )

    assert resumo.extracoes_nao_gravadas == 1
    assert resumo.vagas_enviadas() == 1


class ExtratorQueSoExtraiAlgumas(ExtratorFalso):
    def __init__(self, ids: set[str]) -> None:
        super().__init__({})
        self._ids = ids

    def extrair(self, vagas: list[Vaga]) -> list[ExtracaoDaVaga]:
        self.extraidas.extend(vaga.id_externo for vaga in vagas)
        return [
            ExtracaoDaVaga(id_vaga=vaga.id_externo, area_da_vaga="computacao")
            for vaga in vagas
            if vaga.id_externo in self._ids
        ]


def pontuador_fraco(vagas, extracoes, perfil):
    return [ResultadoMatch(vaga=v, nota=10) for v in vagas if v.id_externo in extracoes]


def test_candidata_sem_extracao_nao_vira_conclusao_de_que_nao_ha_vaga_compativel():
    notificador = NotificadorFalso()

    executar(
        ColetorFalso([vaga(1), vaga(2)]),
        ExtratorQueSoExtraiAlgumas({"1"}),
        notificador,
        RepositorioFalso([usuario()]),
        parametros(nota_minima=40),
        AGORA_DE_TESTE,
        pontuador_fraco,
    )

    assert notificador.textos == []


def test_vaga_ja_entregue_a_todos_os_interessados_nao_vai_para_a_ia():
    extrator = ExtratorFalso({"1": 90})

    executar(
        ColetorFalso([vaga(1)]),
        extrator,
        NotificadorFalso(),
        RepositorioFalso([usuario()], enviadas={("adzuna", "1")}),
        parametros(),
        AGORA_DE_TESTE,
    )

    assert extrator.extraidas == []


class ExtratorQueMarcaUmaVagaComOIdDaOutra(ExtratorFalso):
    def __init__(self) -> None:
        super().__init__({})

    def extrair(self, vagas_pedidas: list[Vaga]) -> list[ExtracaoDaVaga]:
        self.extraidas.extend(item.id_externo for item in vagas_pedidas)
        if len(vagas_pedidas) == 1:
            return [extracao_de_vaga_de_python(vagas_pedidas[0].identidade())]
        return [
            ExtracaoDaVaga(id_vaga="adzuna:2", area_da_vaga="direito"),
            extracao_de_vaga_de_python("adzuna:2"),
        ]


def test_extracao_com_id_de_outra_vaga_nao_substitui_a_verdadeira_no_cache():
    repositorio = RepositorioFalso([usuario()])

    executar(
        ColetorFalso([vaga(1), vaga(2)]),
        ExtratorEmLotes(ExtratorQueMarcaUmaVagaComOIdDaOutra(), 10),
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
    )

    assert set(repositorio.extracoes_guardadas) == {("adzuna", "1"), ("adzuna", "2")}
    assert repositorio.extracoes_guardadas[("adzuna", "2")].area_da_vaga == "computacao"


class ExtratorQueDevolveDuasExtracoesParaAMesmaVaga(ExtratorFalso):
    def __init__(self) -> None:
        super().__init__({})

    def extrair(self, vagas_pedidas: list[Vaga]) -> list[ExtracaoDaVaga]:
        self.extraidas.extend(item.id_externo for item in vagas_pedidas)
        return [
            extracao_de_vaga_de_python("adzuna:1"),
            ExtracaoDaVaga(id_vaga="adzuna:1", area_da_vaga="direito"),
        ]


def test_extracao_que_nao_casa_com_vaga_pendente_e_registrada(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level("WARNING")

    executar(
        ColetorFalso([vaga(1)]),
        ExtratorQueDevolveDuasExtracoesParaAMesmaVaga(),
        NotificadorFalso(),
        RepositorioFalso([usuario()]),
        parametros(),
        AGORA_DE_TESTE,
    )

    assert "adzuna:1" in caplog.text
    assert "descartada" in caplog.text


class RepositorioComHistoricoQuebrado(RepositorioFalso):
    def ids_ja_enviadas(self, usuario: Usuario) -> set[tuple[str, str]]:
        if usuario.id == ID_USUARIO:
            raise ErroDeArmazenamento("falha ao ler os envios")
        return super().ids_ja_enviadas(usuario)


def test_falha_ao_ler_o_historico_de_um_usuario_nao_derruba_os_demais():
    notificador = NotificadorFalso()
    repositorio = RepositorioComHistoricoQuebrado(
        [usuario(), usuario(id_usuario=ID_OUTRO_USUARIO, chat_id="456")]
    )

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )

    assert notificador.chats == ["456"]
    assert set(resumo.enviadas_por_usuario) == {ID_OUTRO_USUARIO}
    assert ("liberar", ID_USUARIO) in repositorio.travas


def test_vagas_de_fontes_diferentes_com_o_mesmo_id_nao_viram_a_mesma_vaga():
    da_adzuna = vaga(42, titulo="Estágio Python")
    da_gupy = vaga(42, titulo="Estágio de Dados", fonte="gupy")
    notificador = NotificadorFalso()
    repositorio = RepositorioEmMemoria([usuario()])

    resumo = executar(
        ColetorFalso([da_adzuna, da_gupy]),
        ExtratorFalso({}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        pontuador=PontuadorFalso({"42": 90}),
    )

    entregues = resumo.enviadas_por_usuario[ID_USUARIO]
    assert [recomendacao.resultado.vaga.identidade() for recomendacao in entregues] == [
        "adzuna:42",
        "gupy:42",
    ]


def test_falha_temporaria_do_telegram_nao_conta_para_pausar_o_perfil():
    repositorio = RepositorioFalso([usuario(chat_id="fora-do-ar")])
    notificador = NotificadorFalso(chats_com_falha_temporaria={"fora-do-ar"})

    for _ in range(3):
        rodar(
            [vaga(1)],
            {"1": 70},
            repositorio=repositorio,
            notificador=notificador,
            falhas_ate_pausar=3,
        )

    assert repositorio.falhas_por_usuario == {}
    assert repositorio.pausados == []


class PontuadorDeBlocosGrandes:
    def __init__(self, notas: dict[str, int]) -> None:
        self._notas = notas

    def __call__(self, vagas: list[Vaga], extracoes: dict, perfil: Perfil) -> list[ResultadoMatch]:
        return [
            ResultadoMatch(
                vaga=vaga_avaliada,
                nota=self._notas[vaga_avaliada.id_externo],
                requisitos_atendidos=[f"requisito {i} " + "detalhado " * 20 for i in range(12)],
                requisitos_nao_atendidos=[f"conferir {i} " + "detalhado " * 20 for i in range(12)],
                diferenciais_nao_atendidos=[
                    f"diferencial {i} " + "detalhado " * 20 for i in range(12)
                ],
            )
            for vaga_avaliada in vagas
            if vaga_avaliada.id_externo in self._notas and vaga_avaliada.chave() in extracoes
        ]


def executar_com_blocos_grandes(notificador, repositorio, quantidade: int):
    vagas = [vaga(numero) for numero in range(1, quantidade + 1)]
    notas = {str(numero): 90 - numero for numero in range(1, quantidade + 1)}
    return executar(
        ColetorFalso(vagas),
        ExtratorFalso({}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        pontuador=PontuadorDeBlocosGrandes(notas),
    )


def test_partes_entregues_antes_da_falha_contam_como_enviadas():
    repositorio = RepositorioFalso([usuario()])
    notificador = NotificadorQueFalhaNoMeio(partes_entregues=2)

    resumo = executar_com_blocos_grandes(notificador, repositorio, quantidade=7)

    entregues = resumo.enviadas_por_usuario[ID_USUARIO]
    assert 0 < len(entregues) < 7
    assert len(repositorio.tokens_gravados) == len(entregues)
    assert repositorio.pausados == []


def test_so_as_vagas_entregues_entram_no_historico_de_envios():
    repositorio = RepositorioFalso([usuario()])
    notificador = NotificadorQueFalhaNoMeio(partes_entregues=2)

    resumo = executar_com_blocos_grandes(notificador, repositorio, quantidade=7)

    entregues = [r.resultado.vaga.id_externo for r in resumo.enviadas_por_usuario[ID_USUARIO]]
    assert repositorio.envios_gravados == [(ID_USUARIO, entregues)]
    assert set(entregues) < {str(numero) for numero in range(1, 8)}


def test_nenhuma_parte_entregue_nao_grava_envio_algum():
    repositorio = RepositorioFalso([usuario()])
    notificador = NotificadorQueFalhaNoMeio(partes_entregues=0)

    resumo = executar_com_blocos_grandes(notificador, repositorio, quantidade=7)

    assert resumo.enviadas_por_usuario == {}
    assert repositorio.tokens_gravados == []


def coleta_incompleta() -> bool:
    return True


def test_coleta_incompleta_segura_a_mensagem_de_quem_ficou_sem_vagas():
    notificador = NotificadorFalso()
    repositorio = RepositorioFalso([usuario(dias_sem_recomendacao=30)])

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 10}),
        notificador,
        repositorio,
        parametros(nota_minima=40),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 10}),
        coleta_incompleta=coleta_incompleta,
    )

    assert resumo.vagas_sem_extracao == 0
    assert notificador.textos == []
    assert repositorio.avisos_de_silencio == []


class ExtratorQueNuncaDevolve(ExtratorFalso):
    def __init__(self, envenenadas: set[str]) -> None:
        super().__init__({})
        self._envenenadas = envenenadas

    def extrair(self, vagas: list[Vaga]) -> list[ExtracaoDaVaga]:
        if any(item.id_externo in self._envenenadas for item in vagas):
            raise ErroDeAvaliacao("Gemini devolveu resposta vazia")
        return super().extrair(vagas)


def rodar_com_vaga_que_nunca_e_extraida(
    repositorio: RepositorioFalso, notificador: NotificadorFalso, agora: datetime
):
    return executar(
        ColetorFalso([vaga(1), vaga(2)]),
        ExtratorEmLotes(ExtratorQueNuncaDevolve({"1"}), 10),
        notificador,
        repositorio,
        parametros(nota_minima=40),
        agora,
        PontuadorFalso({"2": 30}),
    )


def test_avaliacoes_sao_gravadas_mesmo_quando_a_falta_de_extracao_segura_a_mensagem():
    repositorio = RepositorioFalso([usuario(dias_sem_recomendacao=1)])
    notificador = NotificadorFalso()

    rodar_com_vaga_que_nunca_e_extraida(repositorio, notificador, AGORA_DE_TESTE)

    assert notificador.textos == []
    assert repositorio.avaliacoes_gravadas == [(ID_USUARIO, ["2"], "modelo-teste")]


def test_falta_de_extracao_nao_grava_avaliacao_de_destinatario_que_nao_se_revalida():
    class RepositorioIndisponivel(RepositorioFalso):
        def pode_entregar(self, usuario):
            raise ErroDeArmazenamento("banco indisponível")

    repositorio = RepositorioIndisponivel([usuario(dias_sem_recomendacao=1)])

    rodar_com_vaga_que_nunca_e_extraida(repositorio, NotificadorFalso(), AGORA_DE_TESTE)

    assert repositorio.avaliacoes_gravadas == []


def rodar_nos_momentos(
    repositorio: RepositorioEmMemoria,
    notificador: NotificadorFalso,
    momentos: list[datetime],
    vagas_por_momento: list[list[Vaga]] | None = None,
    envenenadas: frozenset[str] = frozenset({"1"}),
) -> list[int]:
    mensagens = []
    for indice, momento in enumerate(momentos):
        vagas_do_momento = vagas_por_momento[indice] if vagas_por_momento else [vaga(1), vaga(2)]
        executar(
            ColetorFalso(vagas_do_momento),
            ExtratorEmLotes(ExtratorQueNuncaDevolve(set(envenenadas)), 10),
            notificador,
            repositorio,
            parametros(nota_minima=40),
            momento,
            PontuadorFalso({"2": 30}),
        )
        mensagens.append(len(notificador.textos))
    return mensagens


def dias_seguidos(quantidade: int) -> list[datetime]:
    return [AGORA_DE_TESTE + timedelta(days=dia) for dia in range(quantidade)]


def test_recomendacao_de_ontem_e_unica_candidata_sem_extracao_seguram_a_mensagem():
    notificador = NotificadorFalso()

    rodar_nos_momentos(
        RepositorioFalso([usuario(dias_sem_recomendacao=1)]),
        notificador,
        dias_seguidos(1),
        [[vaga(1)]],
    )

    assert notificador.textos == []


def test_primeiro_dia_de_falha_de_vaga_nova_segura_mesmo_sem_recomendacao_ha_cinco_dias():
    notificador = NotificadorFalso()

    rodar_nos_momentos(
        RepositorioFalso([usuario(dias_sem_recomendacao=5)]),
        notificador,
        dias_seguidos(1),
        [[vaga(1)]],
    )

    assert notificador.textos == []


def test_perfil_novo_com_candidata_sem_extracao_segura_a_mensagem():
    notificador = NotificadorFalso()

    rodar_nos_momentos(
        RepositorioFalso([usuario(dias_sem_recomendacao=0)]), notificador, dias_seguidos(1)
    )

    assert notificador.textos == []


def test_perfil_criado_ha_dez_dias_nao_estreia_com_nenhuma_vaga_por_falta_de_extracao():
    repositorio = RepositorioFalso([usuario(dias_sem_recomendacao=10)])
    notificador = NotificadorFalso()

    rodar_nos_momentos(repositorio, notificador, dias_seguidos(1))

    assert notificador.textos == []
    assert repositorio.avisos_de_silencio == []


def test_coleta_incompleta_ainda_entrega_a_quem_tem_recomendacao():
    notificador = NotificadorFalso()

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        notificador,
        RepositorioFalso([usuario()]),
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
        coleta_incompleta=coleta_incompleta,
    )

    assert resumo.vagas_enviadas() == 1
    assert len(notificador.textos) == 1


class ColetorQueParaNoMeio(ColetorFalso):
    def __init__(self, vagas: list[Vaga]) -> None:
        super().__init__(vagas)
        self.parou_no_meio = False

    def coletar(self) -> list[Vaga]:
        self.parou_no_meio = True
        return super().coletar()


def test_coleta_incompleta_e_consultada_depois_da_coleta():
    coletor = ColetorQueParaNoMeio([])
    notificador = NotificadorFalso()

    executar(
        coletor,
        ExtratorFalso({}),
        notificador,
        RepositorioFalso([usuario()]),
        parametros(),
        AGORA_DE_TESTE,
        coleta_incompleta=lambda: coletor.parou_no_meio,
    )

    assert notificador.textos == []


def test_queda_total_do_avaliador_segura_a_mensagem_de_todos():
    usuarios = [
        usuario(ID_USUARIO, "1", dias_sem_recomendacao=1),
        usuario(ID_OUTRO_USUARIO, "2", dias_sem_recomendacao=5),
        usuario(UUID(int=3), "3", dias_sem_recomendacao=10),
    ]
    notificador = NotificadorFalso()

    executar(
        ColetorFalso([vaga(1), vaga(2)]),
        ExtratorQueNaoDevolveNada({}),
        notificador,
        RepositorioFalso(usuarios),
        parametros(nota_minima=40),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90, "2": 90}),
    )

    assert notificador.textos == []


def test_vaga_que_falta_em_tres_dias_diferentes_para_de_segurar_a_mensagem():
    notificador = NotificadorFalso()

    mensagens = rodar_nos_momentos(RepositorioFalso([usuario()]), notificador, dias_seguidos(3))

    assert mensagens == [0, 0, 1]
    assert "Nenhuma vaga nova compatível" in notificador.textos[0]


def test_vaga_nova_sem_extracao_segura_a_mensagem_mesmo_com_a_velha_ja_liberada():
    mensagens = rodar_nos_momentos(
        RepositorioFalso([usuario(dias_sem_recomendacao=5)]),
        NotificadorFalso(),
        dias_seguidos(3),
        [[vaga(1)], [vaga(1)], [vaga(1), vaga(3)]],
        envenenadas=frozenset({"1", "3"}),
    )

    assert mensagens == [0, 0, 0]


def test_execucoes_no_mesmo_dia_de_brasilia_contam_um_dia_so():
    momentos = [
        AGORA_DE_TESTE,
        AGORA_DE_TESTE + timedelta(hours=14),
        AGORA_DE_TESTE + timedelta(days=1),
        AGORA_DE_TESTE + timedelta(days=2),
    ]

    mensagens = rodar_nos_momentos(RepositorioFalso([usuario()]), NotificadorFalso(), momentos)

    assert mensagens == [0, 0, 0, 1]


def test_aviso_de_silencio_volta_quando_a_vaga_falta_em_tres_dias():
    repositorio = RepositorioFalso([usuario(dias_sem_recomendacao=30)])
    notificador = NotificadorFalso()

    mensagens = rodar_nos_momentos(repositorio, notificador, dias_seguidos(3))

    assert mensagens == [0, 0, 1]
    assert "Já são 32 dias sem nenhuma recomendação" in notificador.textos[0]
    assert repositorio.avisos_de_silencio == [ID_USUARIO]


def test_modo_local_sem_historico_nao_fica_preso_pela_vaga_sem_extracao():
    notificador = NotificadorFalso()

    rodar_nos_momentos(RepositorioDoModoLocal([usuario()]), notificador, dias_seguidos(1))

    assert "Nenhuma vaga nova compatível" in notificador.textos[0]


class RepositorioQueNaoRegistraDiasSemExtracao(RepositorioFalso):
    def registrar_vagas_sem_extracao(self, vagas, dia):
        raise ErroDeArmazenamento("coluna dias_sem_extracao não existe")


def test_sem_registro_dos_dias_sem_extracao_a_falta_segue_segurando_a_mensagem():
    mensagens = rodar_nos_momentos(
        RepositorioQueNaoRegistraDiasSemExtracao([usuario(dias_sem_recomendacao=30)]),
        NotificadorFalso(),
        dias_seguidos(3),
    )

    assert mensagens == [0, 0, 0]


def usuario_que_respondeu(resposta: bool | None) -> Usuario:
    base = usuario()
    perfil = base.perfil.model_copy(update={"pessoa_com_deficiencia": resposta})
    return base.model_copy(update={"perfil": perfil})


def vaga_exclusiva_para_pcd(numero: int) -> Vaga:
    return vaga(numero, titulo="Estágio Python - PCD")


def test_vaga_pcd_compativel_vem_primeiro_para_quem_e_pcd_mesmo_com_nota_menor():
    selecionadas, notificador, _ = rodar(
        [vaga_exclusiva_para_pcd(1), vaga(2), vaga(3)],
        {"1": 50, "2": 90, "3": 80},
        quantidade=2,
        repositorio=RepositorioFalso([usuario_que_respondeu(True)]),
    )

    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["1", "2"]
    assert [resultado.nota for resultado in selecionadas] == [50, 90]
    texto = notificador.textos[0]
    assert texto.index("Empresa 1") < texto.index("Empresa 2")
    assert "Vaga exclusiva para PCD" in texto
    assert "Empresa 3" not in texto


def test_vaga_pcd_abaixo_da_nota_minima_fica_fora_mesmo_para_quem_e_pcd():
    selecionadas, _, _ = rodar(
        [vaga_exclusiva_para_pcd(1), vaga(2)],
        {"1": 35, "2": 90},
        nota_minima=40,
        repositorio=RepositorioFalso([usuario_que_respondeu(True)]),
    )

    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["2"]


def test_quem_nao_e_pcd_nao_recebe_vaga_exclusiva_nem_a_pontua():
    selecionadas, notificador, pontuador = rodar(
        [vaga_exclusiva_para_pcd(1), vaga(2)],
        {"1": 95, "2": 60},
        repositorio=RepositorioFalso([usuario_que_respondeu(False)]),
    )

    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["2"]
    assert "1" not in pontuador.pontuadas
    assert "Empresa 1" not in notificador.textos[0]


def test_quem_nao_informou_recebe_vaga_pcd_na_ordem_da_nota_e_com_aviso():
    selecionadas, notificador, _ = rodar(
        [vaga_exclusiva_para_pcd(1), vaga(2)],
        {"1": 50, "2": 90},
        repositorio=RepositorioFalso([usuario_que_respondeu(None)]),
    )

    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["2", "1"]
    assert "Vaga exclusiva para pessoas com deficiência (PCD)" in notificador.textos[0]


class RepositorioComVagasEncerradas(RepositorioFalso):
    def __init__(self, usuarios: list[Usuario], encerradas: list[Vaga]) -> None:
        super().__init__(usuarios)
        self._encerradas = encerradas

    def vagas_encerradas(self) -> list[Vaga]:
        return list(self._encerradas)


class RepositorioSemLeituraDasEncerradas(RepositorioFalso):
    def vagas_encerradas(self) -> list[Vaga]:
        raise ErroDeArmazenamento("falha ao ler as vagas encerradas")


DESCRICAO_DO_ANUNCIO = (
    "Estágio em desenvolvimento de sistemas para estudantes de tecnologia com conhecimento em "
    "SQL HTML e Java inglês intermediário atuação presencial no Rio de Janeiro em empresa de "
    "serviços portuários e logísticos"
)


def anuncio(numero: int, empresa: str, sufixo: str = "") -> Vaga:
    return vaga(numero).model_copy(
        update={"empresa": empresa, "descricao": f"{DESCRICAO_DO_ANUNCIO}{sufixo}"}
    )


def rodar_com(
    repositorio: RepositorioFalso, coletadas: list[Vaga] | None = None
) -> tuple[list[str], ExtratorFalso, NotificadorFalso]:
    coletadas = coletadas if coletadas is not None else [vaga(1), vaga(2)]
    notas = {item.id_externo: 90 - int(item.id_externo) for item in coletadas}
    extrator = ExtratorFalso(notas)
    notificador = NotificadorFalso()
    resumo = executar(
        ColetorFalso(coletadas),
        extrator,
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso(notas),
    )
    enviadas = resumo.enviadas_por_usuario.get(ID_USUARIO, [])
    return [item.resultado.vaga.id_externo for item in enviadas], extrator, notificador


def test_vaga_marcada_como_encerrada_nao_e_extraida_nem_enviada_a_ninguem():
    repositorio = RepositorioComVagasEncerradas(
        [usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")], [vaga(1)]
    )

    enviadas, extrator, notificador = rodar_com(repositorio)

    assert enviadas == ["2"]
    assert extrator.extraidas == ["2"]
    assert all("Empresa 1" not in texto for texto in notificador.textos)


def test_encerrada_em_outra_fonte_com_o_mesmo_numero_nao_tira_a_vaga():
    repositorio = RepositorioComVagasEncerradas([usuario()], [vaga(1, fonte="jooble")])

    enviadas, _, _ = rodar_com(repositorio)

    assert enviadas == ["1", "2"]


def test_republicacao_da_vaga_encerrada_pela_mesma_empresa_tambem_fica_de_fora():
    encerrada = anuncio(1, "Wilson Sons")

    so_a_republicacao, _, _ = rodar_com(
        RepositorioComVagasEncerradas([usuario()], [encerrada]),
        [anuncio(9, "WILSON SONS"), vaga(2)],
    )
    as_duas_com_republicacao_maior, _, _ = rodar_com(
        RepositorioComVagasEncerradas([usuario()], [encerrada]),
        [encerrada, anuncio(9, "Empresa não informada", " e benefícios"), vaga(2)],
    )

    assert so_a_republicacao == ["2"]
    assert as_duas_com_republicacao_maior == ["2"]


class RepositorioComMarcacoesDeCadaUm(RepositorioComVagasEncerradas):
    def __init__(
        self,
        usuarios: list[Usuario],
        encerradas: list[Vaga],
        marcadas_por_usuario: dict[UUID, list[Vaga]],
    ) -> None:
        super().__init__(usuarios, encerradas)
        self._marcadas_por_usuario = marcadas_por_usuario

    def recusas_do_usuario(self, usuario: Usuario) -> RecusasDoUsuario:
        return RecusasDoUsuario(vagas_que_nao_voltam=self._marcadas_por_usuario.get(usuario.id, []))


def enviadas_a_cada_um(
    repositorio: RepositorioFalso, coletadas: list[Vaga]
) -> dict[UUID, list[str]]:
    notas = {item.id_externo: 90 - int(item.id_externo) for item in coletadas}
    resumo = executar(
        ColetorFalso(coletadas),
        ExtratorFalso(notas),
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso(notas),
    )
    return {
        id_usuario: [item.resultado.vaga.id_externo for item in enviadas]
        for id_usuario, enviadas in resumo.enviadas_por_usuario.items()
    }


def test_republicacao_de_outra_empresa_so_deixa_de_chegar_a_quem_marcou_a_vaga():
    encerrada = anuncio(1, "Wilson Sons")
    repositorio = RepositorioComMarcacoesDeCadaUm(
        [usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")],
        [encerrada],
        {ID_USUARIO: [encerrada]},
    )

    enviadas = enviadas_a_cada_um(
        repositorio, [encerrada, anuncio(9, "Agência de Estágios"), vaga(2)]
    )

    assert enviadas == {ID_USUARIO: ["2"], ID_OUTRO_USUARIO: ["2", "9"]}


def test_marcacao_sem_efeito_para_os_outros_ainda_tira_a_vaga_de_quem_marcou():
    marcada = anuncio(1, "Wilson Sons")
    repositorio = RepositorioComMarcacoesDeCadaUm(
        [usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")],
        [],
        {ID_USUARIO: [marcada]},
    )

    enviadas = enviadas_a_cada_um(repositorio, [anuncio(9, "Wilson Sons"), vaga(2)])

    assert enviadas == {ID_USUARIO: ["2"], ID_OUTRO_USUARIO: ["2", "9"]}


def test_falha_ao_ler_as_vagas_encerradas_nao_impede_a_entrega():
    enviadas, _, _ = rodar_com(RepositorioSemLeituraDasEncerradas([usuario()]))

    assert enviadas == ["1", "2"]


def test_mensagem_com_vagas_registra_o_atendimento_do_perfil():
    repositorio = RepositorioFalso([usuario()])

    selecionadas, _, _ = rodar([vaga(1)], {"1": 90}, repositorio=repositorio)

    assert len(selecionadas) == 1
    assert repositorio.atendimentos == [ID_USUARIO]


def test_mensagem_sem_vaga_compativel_registra_o_atendimento_do_perfil():
    repositorio = RepositorioFalso([usuario()])

    _, notificador, _ = rodar([], {}, repositorio=repositorio)

    assert "Nenhuma vaga nova compatível" in notificador.textos[0]
    assert repositorio.atendimentos == [ID_USUARIO]


def test_mensagem_segurada_por_falta_de_extracao_nao_registra_o_atendimento():
    repositorio = RepositorioFalso([usuario()])
    notificador = NotificadorFalso()

    executar(
        ColetorFalso([vaga(1)]),
        ExtratorQueNaoDevolveNada({}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )

    assert notificador.textos == []
    assert repositorio.atendimentos == []


def test_mensagem_segurada_por_coleta_incompleta_nao_registra_o_atendimento():
    repositorio = RepositorioFalso([usuario()])
    notificador = NotificadorFalso()

    executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 10}),
        notificador,
        repositorio,
        parametros(nota_minima=40),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 10}),
        coleta_incompleta=coleta_incompleta,
    )

    assert notificador.textos == []
    assert repositorio.atendimentos == []


@pytest.mark.parametrize(("vagas", "notas"), [([vaga(1)], {"1": 90}), ([], {})])
def test_falha_temporaria_do_telegram_nao_registra_o_atendimento(
    vagas: list[Vaga], notas: dict[str, int]
):
    repositorio = RepositorioFalso([usuario(chat_id="fora-do-ar")])
    notificador = NotificadorFalso(chats_com_falha_temporaria={"fora-do-ar"})

    rodar(vagas, notas, repositorio=repositorio, notificador=notificador)

    assert repositorio.atendimentos == []


@pytest.mark.parametrize(("vagas", "notas"), [([vaga(1)], {"1": 90}), ([], {})])
def test_destinatario_que_recusa_a_mensagem_tem_o_atendimento_decidido(
    vagas: list[Vaga], notas: dict[str, int]
):
    repositorio = RepositorioFalso([usuario(chat_id="bloqueado")])
    notificador = NotificadorFalso(chats_com_erro={"bloqueado"})

    rodar(vagas, notas, repositorio=repositorio, notificador=notificador)

    assert notificador.chats == []
    assert repositorio.atendimentos == [ID_USUARIO]


def test_partes_entregues_antes_da_falha_registram_o_atendimento():
    repositorio = RepositorioFalso([usuario()])

    executar_com_blocos_grandes(NotificadorQueFalhaNoMeio(partes_entregues=2), repositorio, 7)

    assert repositorio.atendimentos == [ID_USUARIO]


def test_nenhuma_parte_entregue_nao_registra_o_atendimento():
    repositorio = RepositorioFalso([usuario()])

    executar_com_blocos_grandes(NotificadorQueFalhaNoMeio(partes_entregues=0), repositorio, 7)

    assert repositorio.atendimentos == []


def test_falha_ao_ler_o_historico_nao_registra_o_atendimento_de_quem_ficou_sem_mensagem():
    repositorio = RepositorioComHistoricoQuebrado(
        [usuario(), usuario(id_usuario=ID_OUTRO_USUARIO, chat_id="456")]
    )

    rodar([vaga(1)], {"1": 90}, repositorio=repositorio)

    assert repositorio.atendimentos == [ID_OUTRO_USUARIO]


def test_destinatario_que_sai_durante_a_execucao_nao_tem_o_atendimento_registrado():
    repositorio = RepositorioFalso([usuario()])

    class ColetorComSaida(ColetorFalso):
        def coletar(self):
            repositorio._usuarios.clear()
            return super().coletar()

    executar(
        ColetorComSaida([vaga(1)]),
        ExtratorFalso({"1": 90}),
        NotificadorFalso(),
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )

    assert repositorio.atendimentos == []


class ColetorForaDoAr(ColetorFalso):
    def coletar(self) -> list[Vaga]:
        raise ErroDeColeta("Nenhuma fonte respondeu: adzuna: Adzuna respondeu HTTP 503")


def test_coleta_que_falha_nao_registra_atendimento_algum():
    repositorio = RepositorioFalso([usuario(), usuario(ID_OUTRO_USUARIO, "456")])
    notificador = NotificadorFalso()

    with pytest.raises(ErroDeColeta):
        executar(
            ColetorForaDoAr([]),
            ExtratorFalso({}),
            notificador,
            repositorio,
            parametros(),
            AGORA_DE_TESTE,
        )

    assert notificador.textos == []
    assert repositorio.atendimentos == []


class RepositorioQueNaoRegistraAtendimento(RepositorioFalso):
    def marcar_entregas_imediatas_atendidas(self, perfis: list[UUID]) -> None:
        raise ErroDeArmazenamento("banco caiu")


def test_falha_ao_registrar_o_atendimento_vira_aviso_e_nao_para_os_demais(
    caplog: pytest.LogCaptureFixture,
):
    repositorio = RepositorioQueNaoRegistraAtendimento(
        [usuario(), usuario(ID_OUTRO_USUARIO, "456")]
    )
    notificador = NotificadorFalso()

    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorFalso({"1": 90}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({"1": 90}),
    )

    assert notificador.chats == ["123", "456"]
    assert set(resumo.enviadas_por_usuario) == {ID_USUARIO, ID_OUTRO_USUARIO}
    assert "não foi marcada como atendida" in caplog.text


class RepositorioQueRegistraAtendimentoNaOrdem(RepositorioFalso):
    def marcar_entregas_imediatas_atendidas(self, perfis: list[UUID]) -> None:
        self.travas.extend(("atendido", perfil) for perfil in perfis)


def test_atendimento_e_registrado_antes_de_liberar_a_trava_do_perfil():
    repositorio = RepositorioQueRegistraAtendimentoNaOrdem([usuario()])

    rodar([vaga(1)], {"1": 90}, repositorio=repositorio)

    assert repositorio.travas == [
        ("travar", ID_USUARIO),
        ("atendido", ID_USUARIO),
        ("liberar", ID_USUARIO),
    ]


NUL = chr(0)
METADE_DE_EMOJI = chr(0xD83D)


def textos_de(valor: object) -> list[str]:
    if isinstance(valor, str):
        return [valor]
    if isinstance(valor, dict):
        valor = list(valor.values())
    if isinstance(valor, list | tuple):
        return [texto for item in valor for texto in textos_de(item)]
    return []


def gravar_como_o_postgres(modelos: list[BaseModel]) -> None:
    for texto in textos_de([modelo.model_dump() for modelo in modelos]):
        texto.encode("utf-8")
        if NUL in texto:
            raise ErroDeArmazenamento("Falha ao gravar: DataError")


class RepositorioQueRecusaTextoComoOPostgres(RepositorioFalso):
    def guardar_extracoes(self, extracoes: list[tuple[Vaga, ExtracaoDaVaga]], modelo: str) -> None:
        gravar_como_o_postgres([item for par in extracoes for item in par])
        super().guardar_extracoes(extracoes, modelo)

    def registrar_vagas_sem_extracao(self, vagas, dia):
        gravar_como_o_postgres(vagas)
        return super().registrar_vagas_sem_extracao(vagas, dia)

    def guardar_avaliacoes(self, usuario, avaliadas, modelo) -> None:
        gravar_como_o_postgres(avaliadas)
        super().guardar_avaliacoes(usuario, avaliadas, modelo)

    def registrar_envios(self, usuario, enviadas) -> None:
        gravar_como_o_postgres(enviadas)
        super().registrar_envios(usuario, enviadas)


class NotificadorQueCodificaComoOHttpx(NotificadorFalso):
    def enviar(self, chat_id: str, texto: str) -> None:
        texto.encode("utf-8")
        super().enviar(chat_id, texto)


class ExtratorQueDevolveTextoInvalido(ExtratorFalso):
    def extrair(self, vagas: list[Vaga]) -> list[ExtracaoDaVaga]:
        return [
            ExtracaoDaVaga.model_validate(
                {
                    "id_vaga": vaga.identidade(),
                    "area_da_vaga": "computacao",
                    "cursos_aceitos": ["Engenharia de Software"],
                    "habilidades_obrigatorias": ["Python" + NUL, "Docker" + METADE_DE_EMOJI],
                    "alerta_pegadinha": "Exige experiência" + NUL,
                }
            )
            for vaga in vagas
        ]


def test_texto_invalido_da_fonte_e_da_ia_nao_impede_gravar_extracao_e_envio():
    coletadas = [
        Vaga(**(vaga(1).model_dump() | {"titulo": "Estágio Python" + NUL})),
        Vaga(
            **(
                vaga(2).model_dump()
                | {"descricao": f"Python e Docker no dia a dia, com bolsa e vale {METADE_DE_EMOJI}"}
            )
        ),
    ]
    repositorio = RepositorioQueRecusaTextoComoOPostgres([usuario()])
    notificador = NotificadorQueCodificaComoOHttpx()

    resumo = executar(
        ColetorFalso(coletadas),
        ExtratorQueDevolveTextoInvalido({}),
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
    )

    assert resumo.extracoes_nao_gravadas == 0
    assert set(repositorio.extracoes_guardadas) == {("adzuna", "1"), ("adzuna", "2")}
    assert repositorio.envios_gravados == [(ID_USUARIO, ["1", "2"])]
    assert NUL not in notificador.textos[0]


ORIGEM_EMPREGO_PT = OrigemDoAnuncio(parceiro="Emprego", id_do_parceiro="79986")
ORIGEM_EMPREGOS = OrigemDoAnuncio(parceiro="Empregos")
ORIGEM_SOURCESTACK = OrigemDoAnuncio(parceiro="SourceStack", id_do_parceiro="506674")


def vaga_da_adzuna_antes_da_pagina(numero: int) -> Vaga:
    return vaga(numero).model_copy(update={"origem": None})


class EnriquecedorComOrigens:
    def __init__(self, origens: dict[str, OrigemDoAnuncio | None]) -> None:
        self._origens = origens

    def __call__(self, vagas: list[Vaga]) -> list[Vaga]:
        return [
            item.model_copy(update={"origem": self._origens.get(item.id_externo)}) for item in vagas
        ]


def executar_com_origens(
    origens: dict[str, OrigemDoAnuncio | None], usuarios: list[Usuario] | None = None
) -> tuple[ResumoDaExecucao, ExtratorFalso, NotificadorFalso, RepositorioFalso]:
    extrator = ExtratorFalso({})
    notificador = NotificadorFalso()
    repositorio = RepositorioFalso(usuarios or [usuario()])
    resumo = executar(
        ColetorFalso([vaga_da_adzuna_antes_da_pagina(int(numero)) for numero in origens]),
        extrator,
        notificador,
        repositorio,
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({numero: 90 - int(numero) for numero in origens}),
        enriquecer=EnriquecedorComOrigens(origens),
    )
    return resumo, extrator, notificador, repositorio


def ids_enviados(resumo: ResumoDaExecucao, id_usuario: UUID = ID_USUARIO) -> list[str]:
    return [item.resultado.vaga.id_externo for item in resumo.enviadas_por_usuario[id_usuario]]


def test_vaga_do_emprego_pt_nao_chega_a_extracao_nem_ao_estudante():
    resumo, extrator, notificador, repositorio = executar_com_origens(
        {"1": ORIGEM_EMPREGO_PT, "2": ORIGEM_SOURCESTACK}
    )

    assert extrator.extraidas == ["2"]
    assert ids_enviados(resumo) == ["2"]
    assert "Empresa 2" in notificador.textos[0]
    assert "Empresa 1" not in notificador.textos[0]
    assert repositorio.envios_gravados == [(ID_USUARIO, ["2"])]
    assert repositorio.avaliacoes_gravadas == [(ID_USUARIO, ["2"], "modelo-teste")]
    assert set(repositorio.extracoes_guardadas) == {("adzuna", "2")}


def test_vaga_do_emprego_pt_sai_para_todos_os_perfis_que_a_tinham_como_candidata():
    resumo, extrator, notificador, _ = executar_com_origens(
        {"1": ORIGEM_EMPREGO_PT, "2": ORIGEM_SOURCESTACK},
        [usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")],
    )

    assert extrator.extraidas == ["2"]
    assert ids_enviados(resumo) == ["2"]
    assert ids_enviados(resumo, ID_OUTRO_USUARIO) == ["2"]
    assert all("Empresa 1" not in texto for texto in notificador.textos)


def test_dia_so_com_vaga_do_emprego_pt_vira_mensagem_sem_vagas_e_nao_mensagem_segurada():
    resumo, extrator, notificador, _ = executar_com_origens({"1": ORIGEM_EMPREGO_PT})

    assert extrator.extraidas == []
    assert resumo.enviadas_por_usuario == {}
    assert resumo.mensagens_seguradas_por_falta_de_extracao == 0
    assert resumo.vagas_sem_extracao == 0
    assert "Nenhuma vaga nova compatível" in notificador.textos[0]


def test_vaga_do_emprego_pt_e_reconhecida_so_pelo_identificador_ou_so_pelo_nome():
    _, extrator, _, _ = executar_com_origens(
        {
            "1": OrigemDoAnuncio(id_do_parceiro="79986"),
            "2": OrigemDoAnuncio(parceiro=" emprego "),
            "3": ORIGEM_SOURCESTACK,
        }
    )

    assert extrator.extraidas == ["3"]


def test_vaga_da_adzuna_sem_origem_identificada_sai_antes_da_extracao():
    resumo, extrator, _, _ = executar_com_origens(
        {"1": None, "2": OrigemDoAnuncio(), "3": ORIGEM_SOURCESTACK}
    )

    assert extrator.extraidas == ["3"]
    assert ids_enviados(resumo) == ["3"]
    assert resumo.vagas_sem_origem_identificada == 2
    assert resumo.vagas_unicas == 1


def test_minoria_sem_origem_sai_sem_tornar_a_coleta_incompleta(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level("INFO", logger="radar.pipeline")

    resumo, _, notificador, _ = executar_com_origens(
        {"1": OrigemDoAnuncio(), "2": ORIGEM_EMPREGO_PT, "3": ORIGEM_EMPREGO_PT}
    )

    assert "1 vagas sem origem identificada ficaram de fora antes da extração" in caplog.text
    assert "a coleta conta como incompleta" not in caplog.text
    assert not resumo.coleta_incompleta_pela_origem
    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 0
    assert len(notificador.textos) == 1


def test_metade_sem_origem_ainda_nao_torna_a_coleta_incompleta():
    resumo, _, notificador, _ = executar_com_origens(
        {"1": OrigemDoAnuncio(), "2": ORIGEM_EMPREGO_PT}
    )

    assert resumo.vagas_sem_origem_identificada == 1
    assert not resumo.coleta_incompleta_pela_origem
    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 0
    assert len(notificador.textos) == 1


def test_maioria_sem_origem_segura_a_mensagem_de_quem_ficou_sem_vaga(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level("INFO", logger="radar.pipeline")

    resumo, extrator, notificador, _ = executar_com_origens(
        {"1": OrigemDoAnuncio(), "2": OrigemDoAnuncio()}
    )

    assert extrator.extraidas == []
    assert notificador.textos == []
    assert resumo.coleta_incompleta_pela_origem
    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 1
    assert "a coleta conta como incompleta" in caplog.text


def test_maioria_sem_origem_nao_segura_quem_ainda_tem_vaga():
    resumo, _, notificador, _ = executar_com_origens(
        {"1": None, "2": OrigemDoAnuncio(), "3": ORIGEM_SOURCESTACK}
    )

    assert ids_enviados(resumo) == ["3"]
    assert len(notificador.textos) == 1


def test_vaga_de_fonte_que_nao_exige_origem_segue_sem_ela():
    da_jooble = vaga(1, fonte="jooble")
    resumo, extrator = executar_com_vagas_que_ja_trazem_a_origem([da_jooble], {})

    assert da_jooble.origem is None
    assert extrator.extraidas == ["1"]
    assert resumo.vagas_sem_origem_identificada == 0


def test_vaga_do_empregos_de_nome_parecido_segue_no_fluxo():
    resumo, extrator, notificador, _ = executar_com_origens({"1": ORIGEM_EMPREGOS})

    assert extrator.extraidas == ["1"]
    assert ids_enviados(resumo) == ["1"]
    assert "Empresa 1" in notificador.textos[0]


def test_informa_no_log_quantas_vagas_sairam_pela_origem(caplog: pytest.LogCaptureFixture):
    caplog.set_level("INFO", logger="radar.pipeline")

    executar_com_origens({"1": ORIGEM_EMPREGO_PT, "2": ORIGEM_EMPREGO_PT, "3": ORIGEM_SOURCESTACK})

    assert "2 vagas de origem bloqueada ficaram de fora antes da extração" in caplog.text


def test_execucao_sem_vaga_de_origem_bloqueada_nao_fala_dela_no_log(
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level("INFO", logger="radar.pipeline")

    executar_com_origens({"1": ORIGEM_SOURCESTACK, "2": None})

    assert "origem bloqueada" not in caplog.text


def test_resumo_conta_as_vagas_que_sairam_pela_origem_e_as_paginas_sem_origem():
    resumo, _, _, _ = executar_com_origens(
        {
            "1": ORIGEM_EMPREGO_PT,
            "2": ORIGEM_SOURCESTACK,
            "3": None,
            "4": OrigemDoAnuncio(),
            "5": ORIGEM_EMPREGO_PT,
        }
    )

    assert resumo.vagas_de_origem_bloqueada == 2
    assert resumo.vagas_sem_origem_identificada == 2
    assert resumo.paginas_de_anuncio_lidas == 4
    assert resumo.paginas_de_anuncio_sem_origem == 1
    assert resumo.vagas_coletadas == 5
    assert resumo.vagas_unicas == 1
    assert resumo.vagas_candidatas == 1
    assert resumo.vagas_extraidas_agora == 1


def test_resumo_sem_pagina_lida_nao_conta_origem_nenhuma():
    resumo, _, _, _ = executar_com_origens({"1": None, "2": None})

    assert resumo.vagas_de_origem_bloqueada == 0
    assert resumo.paginas_de_anuncio_lidas == 0
    assert resumo.paginas_de_anuncio_sem_origem == 0


def test_resumo_conta_a_pagina_de_cada_vaga_uma_vez_mesmo_candidata_de_dois_perfis():
    resumo, _, _, _ = executar_com_origens(
        {"1": ORIGEM_EMPREGO_PT, "2": OrigemDoAnuncio()},
        [usuario(), usuario(ID_OUTRO_USUARIO, chat_id="456")],
    )

    assert resumo.vagas_de_origem_bloqueada == 1
    assert resumo.paginas_de_anuncio_lidas == 2
    assert resumo.paginas_de_anuncio_sem_origem == 1


def vaga_com_origem_informada_pela_fonte(numero: int, dominio: str) -> Vaga:
    return vaga(numero, fonte="jooble").model_copy(
        update={"origem": OrigemDoAnuncio(dominio=dominio)}
    )


def executar_com_vagas_que_ja_trazem_a_origem(
    vagas: list[Vaga], origens_das_paginas: dict[str, OrigemDoAnuncio | None]
) -> tuple[ResumoDaExecucao, ExtratorFalso]:
    def enriquecer(candidatas: list[Vaga]) -> list[Vaga]:
        return [
            item.model_copy(update={"origem": origens_das_paginas[item.id_externo]})
            if item.id_externo in origens_das_paginas
            else item
            for item in candidatas
        ]

    extrator = ExtratorFalso({})
    resumo = executar(
        ColetorFalso(vagas),
        extrator,
        NotificadorFalso(),
        RepositorioFalso([usuario()]),
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({item.id_externo: 90 - int(item.id_externo) for item in vagas}),
        enriquecer=enriquecer,
    )
    return resumo, extrator


def test_origem_que_a_fonte_ja_informou_nao_conta_como_pagina_de_anuncio_lida():
    resumo, extrator = executar_com_vagas_que_ja_trazem_a_origem(
        [
            vaga_da_adzuna_antes_da_pagina(1),
            vaga_com_origem_informada_pela_fonte(2, "empregos.com.br"),
            vaga_com_origem_informada_pela_fonte(3, "infojobs.com.br"),
            vaga_com_origem_informada_pela_fonte(4, "nube.com.br"),
        ],
        {"1": ORIGEM_SOURCESTACK},
    )

    assert extrator.extraidas == ["1", "2", "3", "4"]
    assert resumo.paginas_de_anuncio_lidas == 1
    assert resumo.paginas_de_anuncio_sem_origem == 0


def test_vaga_que_chega_da_coleta_com_dominio_bloqueado_tambem_sai_antes_da_extracao():
    resumo, extrator = executar_com_vagas_que_ja_trazem_a_origem(
        [
            vaga_com_origem_informada_pela_fonte(1, "empresa.gupy.io"),
            vaga_com_origem_informada_pela_fonte(2, "empregos.com.br"),
            vaga_com_origem_informada_pela_fonte(3, "br.linkedin.com"),
        ],
        {},
    )

    assert extrator.extraidas == ["2"]
    assert resumo.vagas_de_origem_bloqueada == 2
    assert resumo.paginas_de_anuncio_lidas == 0


def test_vaga_da_jooble_presa_na_trava_de_60_entra_na_mensagem_com_a_nota_minima_padrao():
    nota_minima_padrao = Settings.model_fields["nota_minima"].default
    da_jooble = vaga(1, fonte="jooble").model_copy(update={"descricao_completa": False})

    selecionadas, notificador, _ = rodar([da_jooble], {"1": 95}, nota_minima=nota_minima_padrao)

    assert nota_minima_padrao <= LIMITE_DESCRICAO_INCOMPLETA
    assert [resultado.nota for resultado in selecionadas] == [LIMITE_DESCRICAO_INCOMPLETA]
    assert "Fonte: Jooble" in notificador.textos[0]
    assert "nota limitada a 60" in notificador.textos[0]


def test_vaga_da_jooble_fica_atras_da_vaga_completa_de_nota_maior_que_a_trava():
    da_jooble = vaga(1, fonte="jooble").model_copy(update={"descricao_completa": False})
    completa = vaga(2)

    selecionadas, _, _ = rodar([da_jooble, completa], {"1": 95, "2": 61})

    assert [resultado.vaga.id_externo for resultado in selecionadas] == ["2", "1"]


def test_mesmo_anuncio_nas_duas_fontes_sai_com_a_copia_da_adzuna_e_sem_a_trava_de_60():
    da_adzuna = vaga(1).model_copy(
        update={
            "descricao": "Estágio em Python para apoiar o time de dados nas rotinas de análise.",
            "modalidade": None,
        }
    )
    trecho_da_jooble = da_adzuna.model_copy(
        update={
            "id_externo": "2",
            "fonte": "jooble",
            "url": "https://br.jooble.org/jdp/2",
            "descricao": "...apoiar o time de dados nas rotinas de análise com Python " * 5,
            "descricao_completa": False,
        }
    )

    selecionadas, notificador, _ = rodar([trecho_da_jooble, da_adzuna], {"1": 95, "2": 95})

    assert [(resultado.vaga.fonte, resultado.nota) for resultado in selecionadas] == [
        ("adzuna", 95)
    ]
    assert "Adzuna" in notificador.textos[0]
    assert "Jooble" not in notificador.textos[0]
    assert "nota limitada a 60" not in notificador.textos[0]


def estudante_de_direito() -> Usuario:
    return usuario(ID_OUTRO_USUARIO, chat_id="456").model_copy(
        update={"perfil": perfil_exemplo().model_copy(update={"curso": "Direito"})}
    )


def executar_com_a_vaga_de_direito_lida_como(
    origem_da_vaga_de_direito: OrigemDoAnuncio | None,
    origem_das_vagas_de_computacao: OrigemDoAnuncio = ORIGEM_SOURCESTACK,
) -> tuple[ResumoDaExecucao, NotificadorFalso]:
    vaga_de_direito = vaga(4, titulo="Estágio em Direito").model_copy(update={"origem": None})
    vagas = [vaga_da_adzuna_antes_da_pagina(numero) for numero in (1, 2, 3)] + [vaga_de_direito]
    origens = {numero: origem_das_vagas_de_computacao for numero in ("1", "2", "3")}
    notificador = NotificadorFalso()
    resumo = executar(
        ColetorFalso(vagas),
        ExtratorFalso({}),
        notificador,
        RepositorioFalso([usuario(), estudante_de_direito()]),
        parametros(),
        AGORA_DE_TESTE,
        PontuadorFalso({str(numero): 80 for numero in range(1, 5)}),
        enriquecer=EnriquecedorComOrigens(origens | {"4": origem_da_vaga_de_direito}),
    )
    return resumo, notificador


def test_pagina_nao_lida_da_unica_vaga_de_um_perfil_segura_a_mensagem_dele():
    resumo, notificador = executar_com_a_vaga_de_direito_lida_como(None)

    assert resumo.vagas_sem_origem_identificada == 1
    assert notificador.chats == ["123"]
    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 1


def test_pagina_lida_sem_parceiro_da_unica_vaga_de_um_perfil_nao_segura_a_mensagem():
    resumo, notificador = executar_com_a_vaga_de_direito_lida_como(OrigemDoAnuncio())

    assert resumo.vagas_sem_origem_identificada == 1
    assert "456" in notificador.chats
    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 0


def test_pagina_nao_lida_de_vaga_de_outro_perfil_nao_segura_quem_ficou_sem_vaga():
    resumo, notificador = executar_com_a_vaga_de_direito_lida_como(None, ORIGEM_EMPREGO_PT)

    assert resumo.vagas_de_origem_bloqueada == 3
    assert notificador.chats == ["123"]
    assert "Nenhuma vaga nova" in notificador.textos[0]
    assert resumo.mensagens_seguradas_pela_coleta_incompleta == 1


class ExtratorComAreas(ExtratorFalso):
    def __init__(
        self, areas_por_vaga: dict[str, list[str]], habilidades: tuple[str, ...] = ("Excel",)
    ) -> None:
        super().__init__({})
        self._areas_por_vaga = areas_por_vaga
        self._habilidades = list(habilidades)

    def extrair(self, vagas: list[Vaga]) -> list[ExtracaoDaVaga]:
        return [
            ExtracaoDaVaga(
                id_vaga=vaga.identidade(),
                area_da_vaga="administracao",
                areas_da_vaga=self._areas_por_vaga[vaga.id_externo],
                cursos_aceitos=["Administração"],
                habilidades_obrigatorias=self._habilidades,
            )
            for vaga in vagas
        ]


def usuario_de_projetos() -> Usuario:
    interessado = usuario()
    perfil = interessado.perfil.model_copy(
        update={
            "curso": "Administração",
            "periodo": 1,
            "habilidades": ["Excel"],
            "areas_de_interesse": [AreaDeInteresse.GESTAO_DE_PROJETOS],
        }
    )
    return interessado.model_copy(update={"perfil": perfil})


def rodar_com_areas(
    areas_por_vaga: dict[str, list[str]],
    nota_minima: int = 55,
    quantidade: int = 7,
    repositorio: RepositorioFalso | None = None,
    habilidades: tuple[str, ...] = ("Excel",),
):
    notificador = NotificadorFalso()
    repositorio = repositorio or RepositorioFalso([usuario_de_projetos()])
    resumo = executar(
        ColetorFalso([vaga(int(numero), "Estágio em Administração") for numero in areas_por_vaga]),
        ExtratorComAreas(areas_por_vaga, habilidades),
        notificador,
        repositorio,
        parametros(nota_minima=nota_minima, quantidade=quantidade),
        AGORA_DE_TESTE,
    )
    enviadas = resumo.enviadas_por_usuario.get(ID_USUARIO, [])
    return [item.resultado for item in enviadas], notificador, repositorio


def test_dia_sem_vaga_das_areas_marcadas_manda_as_do_curso_com_aviso():
    enviadas, notificador, _ = rodar_com_areas({"1": ["rotinas_administrativas"]})

    assert [resultado.vaga.id_externo for resultado in enviadas] == ["1"]
    assert "Fora das áreas que você marcou" in notificador.textos[0]
    assert "Nenhuma vaga nova compatível" not in notificador.textos[0]


def test_dia_com_vaga_das_areas_marcadas_nao_usa_a_reserva():
    enviadas, notificador, _ = rodar_com_areas(
        {"1": ["gestao_de_projetos"], "2": ["rotinas_administrativas"]}
    )

    assert [resultado.vaga.id_externo for resultado in enviadas] == ["1"]
    assert "Fora das áreas que você marcou" not in notificador.textos[0]


def test_reserva_manda_no_maximo_tres_vagas():
    enviadas, _, _ = rodar_com_areas(
        {str(numero): ["rotinas_administrativas"] for numero in range(1, 6)}
    )

    assert len(enviadas) == 3


def test_reserva_abaixo_da_nota_minima_vira_aviso_de_nenhuma_vaga():
    enviadas, notificador, _ = rodar_com_areas(
        {"1": ["rotinas_administrativas"]}, nota_minima=90, habilidades=("Rust",)
    )

    assert enviadas == []
    assert "Nenhuma vaga nova compatível" in notificador.textos[0]


def test_avaliacao_gravada_da_vaga_da_reserva_e_a_nota_enviada():
    gravadas: list[ResultadoMatch] = []

    class RepositorioQueGuardaAsNotas(RepositorioFalso):
        def guardar_avaliacoes(self, usuario, avaliadas, modelo) -> None:
            gravadas.extend(avaliadas)
            super().guardar_avaliacoes(usuario, avaliadas, modelo)

    enviadas, _, _ = rodar_com_areas(
        {"1": ["rotinas_administrativas"]},
        repositorio=RepositorioQueGuardaAsNotas([usuario_de_projetos()]),
    )

    assert [resultado.nota for resultado in gravadas if resultado.vaga.id_externo == "1"][
        -1
    ] == enviadas[0].nota


def test_perfil_de_computacao_nao_recebe_reserva_no_dia_vazio():
    interessado = usuario()
    perfil = interessado.perfil.model_copy(
        update={"areas_de_interesse": [AreaDeInteresse.DADOS_IA]}
    )
    notificador = NotificadorFalso()
    resumo = executar(
        ColetorFalso([vaga(1)]),
        ExtratorComComputacao({"1": ["suporte_tecnico"]}),
        notificador,
        RepositorioFalso([interessado.model_copy(update={"perfil": perfil})]),
        parametros(nota_minima=55),
        AGORA_DE_TESTE,
    )

    assert resumo.enviadas_por_usuario.get(ID_USUARIO, []) == []
    assert "Nenhuma vaga nova compatível" in notificador.textos[0]


class ExtratorComComputacao(ExtratorComAreas):
    def extrair(self, vagas: list[Vaga]) -> list[ExtracaoDaVaga]:
        return [
            extracao.model_copy(
                update={
                    "area_da_vaga": "computacao",
                    "cursos_aceitos": ["Engenharia de Software"],
                    "habilidades_obrigatorias": ["Python"],
                }
            )
            for extracao in super().extrair(vagas)
        ]


def test_reserva_respeita_a_quantidade_de_vagas_da_mensagem():
    enviadas, _, _ = rodar_com_areas(
        {str(numero): ["rotinas_administrativas"] for numero in range(1, 6)}, quantidade=1
    )

    assert len(enviadas) == 1


def test_log_da_reserva_conta_as_vagas_sem_nomear_nenhuma(caplog: pytest.LogCaptureFixture):
    with caplog.at_level("INFO", logger="radar.pipeline"):
        rodar_com_areas({"1": ["rotinas_administrativas"]})

    linhas = [r.getMessage() for r in caplog.records if "reserva" in r.getMessage()]
    assert linhas
    assert "1 vagas pela reserva" in linhas[0]
    assert "adzuna" not in linhas[0]
