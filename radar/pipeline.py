import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta
from itertools import zip_longest
from uuid import UUID

from pydantic import BaseModel, Field

from radar.avaliacao.descartes import contar_por_motivo, descartes_do_prefiltro
from radar.domain.datas import data_local
from radar.domain.identificadores import trecho_do_id
from radar.domain.models import (
    AberturaSemResposta,
    ChaveDaVaga,
    ExtracaoDaVaga,
    OrigemDoAnuncio,
    Perfil,
    Recomendacao,
    RecusasDoUsuario,
    ResultadoMatch,
    Usuario,
    Vaga,
)
from radar.domain.ports import ColetorDeVagas, ExtratorDeVagas, Notificador, Repositorio
from radar.filtering.duplicatas import (
    remover_duplicatas,
    remover_republicacoes_de,
    republicacao_da_mesma_empresa,
)
from radar.filtering.origem import (
    descarte_sem_origem_generalizado,
    separar_as_de_origem_bloqueada,
    separar_as_sem_origem_identificada,
)
from radar.filtering.prefiltro import filtrar
from radar.matching.avaliacoes import pontuar_vagas
from radar.matching.regras import aplicar_regras_objetivas
from radar.matching.reserva import QUANTIDADE_DA_RESERVA, reserva_fora_das_areas_de_interesse
from radar.notification.formatador import (
    dividir_em_mensagens,
    formatar_mensagem,
    formatar_mensagem_sem_vagas,
    formatar_pergunta_de_feedback,
    formatar_pergunta_do_dia_seguinte,
    recomendacoes_por_parte,
)
from radar.notification.telegram import DestinatarioRecusouAMensagem, ErroDeNotificacao
from radar.storage.errors import ErroDeArmazenamento

logger = logging.getLogger(__name__)

Pontuador = Callable[[list[Vaga], dict[ChaveDaVaga, ExtracaoDaVaga], Perfil], list[ResultadoMatch]]
Enriquecedor = Callable[[list[Vaga]], list[Vaga]]
DiasSemExtracao = dict[ChaveDaVaga, int] | None

DIAS_SEM_EXTRACAO_ATE_SOLTAR_A_MENSAGEM = 3
DIAS_ATE_APAGAR_CADASTRO_PENDENTE = 2
DIAS_ATE_APAGAR_CONTA_NAO_CONFIRMADA = 30


class ErroDeExecucao(Exception):
    pass


def manter_descricoes_como_estao(vagas: list[Vaga]) -> list[Vaga]:
    return vagas


def coleta_completa() -> bool:
    return False


class ParametrosDaExecucao(BaseModel):
    modelo: str
    quantidade: int = Field(ge=1)
    nota_minima: int = Field(ge=0, le=100)
    falhas_ate_pausar: int = Field(ge=1)
    dias_de_silencio_ate_avisar: int = Field(ge=1)
    dias_ate_apagar_conta_excluida: int = Field(ge=1)
    url_de_rastreio: str = ""


class RevalidacaoDeDestinatarios:
    def __init__(self, repositorio: Repositorio) -> None:
        self.repositorio = repositorio
        self.falhas: set[UUID] = set()

    def permite(self, usuario: Usuario) -> bool:
        try:
            return self.repositorio.pode_entregar(usuario)
        except ErroDeArmazenamento as erro:
            self.falhas.add(usuario.id)
            logger.warning(
                "destinatário %s não pôde ser revalidado: %s", trecho_do_id(usuario.id), erro
            )
            return False


class RegistroDasEntregas:
    def __init__(self) -> None:
        self.com_mensagem: set[UUID] = set()
        self.sem_mensagem_por_falha: set[UUID] = set()
        self.seguradas_por_falta_de_extracao: set[UUID] = set()
        self.seguradas_pela_coleta_incompleta: set[UUID] = set()
        self.com_envio_nao_gravado: set[UUID] = set()
        self.ja_atendidos_hoje: set[UUID] = set()
        self.recusaram_a_mensagem: set[UUID] = set()
        self.pausados_por_recusa: set[UUID] = set()

    def mensagem_entregue(self, usuario: Usuario) -> None:
        self.com_mensagem.add(usuario.id)

    def mensagem_perdida(self, usuario: Usuario) -> None:
        self.sem_mensagem_por_falha.add(usuario.id)

    def mensagem_segurada_por_falta_de_extracao(self, usuario: Usuario) -> None:
        self.seguradas_por_falta_de_extracao.add(usuario.id)

    def mensagem_segurada_pela_coleta_incompleta(self, usuario: Usuario) -> None:
        self.seguradas_pela_coleta_incompleta.add(usuario.id)

    def envio_nao_gravado(self, usuario: Usuario) -> None:
        self.com_envio_nao_gravado.add(usuario.id)

    def ja_atendido_hoje(self, usuario: Usuario) -> None:
        self.ja_atendidos_hoje.add(usuario.id)

    def destinatario_recusou(self, usuario: Usuario) -> None:
        self.recusaram_a_mensagem.add(usuario.id)

    def pausado_por_recusa(self, usuario: Usuario) -> None:
        self.pausados_por_recusa.add(usuario.id)


class RegistroDasPerguntas:
    def __init__(self) -> None:
        self.enviadas: set[UUID] = set()
        self.com_falha: set[UUID] = set()


class ResumoDaExecucao(BaseModel):
    usuarios: int
    usuarios_com_falha_de_revalidacao: int = 0
    usuarios_sem_entrega_por_falha_de_revalidacao: int = 0
    usuarios_sem_entrega_por_erro_inesperado: int = 0
    usuarios_com_mensagem: int = 0
    usuarios_sem_mensagem_por_falha: int = 0
    mensagens_seguradas_por_falta_de_extracao: int = 0
    mensagens_seguradas_pela_coleta_incompleta: int = 0
    usuarios_com_envio_nao_gravado: int = 0
    usuarios_ja_atendidos_hoje: int = 0
    usuarios_que_recusaram_a_mensagem: list[UUID] = []
    usuarios_pausados_por_recusa: list[UUID] = []
    falhas_de_limpeza: list[str] = []
    vagas_coletadas: int
    vagas_unicas: int
    vagas_candidatas: int
    vagas_extraidas_agora: int
    vagas_sem_extracao: int = 0
    extracoes_nao_gravadas: int = 0
    vagas_de_origem_bloqueada: int = 0
    vagas_sem_origem_identificada: int = 0
    coleta_incompleta_pela_origem: bool = False
    paginas_de_anuncio_lidas: int = 0
    paginas_de_anuncio_sem_origem: int = 0
    pares_do_prefiltro: int = 0
    descartes_do_prefiltro: dict[str, int] = {}
    perguntas_do_dia_seguinte: int = 0
    perguntas_do_dia_seguinte_com_falha: int = 0
    enviadas_por_usuario: dict[UUID, list[Recomendacao]]

    def atendidos(self) -> int:
        return len(self.enviadas_por_usuario)

    def vagas_enviadas(self) -> int:
        return sum(len(selecionadas) for selecionadas in self.enviadas_por_usuario.values())

    def ninguem_foi_atendido_por_falha(self) -> bool:
        return (
            self.usuarios > 0
            and self.usuarios_com_mensagem == 0
            and self.usuarios_sem_mensagem_por_falha > 0
        )


def executar(
    coletor: ColetorDeVagas,
    extrator: ExtratorDeVagas,
    notificador: Notificador,
    repositorio: Repositorio,
    parametros: ParametrosDaExecucao,
    agora: datetime,
    pontuador: Pontuador = pontuar_vagas,
    enriquecer: Enriquecedor = manter_descricoes_como_estao,
    apenas_o_perfil: UUID | None = None,
    coleta_incompleta: Callable[[], bool] = coleta_completa,
) -> ResumoDaExecucao:
    falhas_de_limpeza = [
        falha
        for falha in (
            apagar_contas_no_prazo(repositorio, parametros.dias_ate_apagar_conta_excluida),
            apagar_cadastros_nao_confirmados(repositorio),
        )
        if falha is not None
    ]
    usuarios = selecionar_usuarios(repositorio.listar_ativos(), apenas_o_perfil)
    coletadas = coletor.coletar()
    incompleta = coleta_incompleta()
    unicas = remover_duplicatas(sem_vagas_encerradas(coletadas, repositorio))
    a_enriquecer = candidatas_de_algum_perfil(unicas, usuarios, repositorio)
    enriquecidas = enriquecer(a_enriquecer)
    origens_lidas = origens_lidas_no_enriquecimento(a_enriquecer, enriquecidas)
    candidatas, de_origem_bloqueada = separar_as_de_origem_bloqueada(enriquecidas)
    candidatas, sem_origem_identificada = separar_as_sem_origem_identificada(candidatas)
    unicas = substituir_enriquecidas(
        sem_as_vagas(unicas, de_origem_bloqueada + sem_origem_identificada), candidatas
    )
    if de_origem_bloqueada:
        logger.info(
            "%d vagas de origem bloqueada ficaram de fora antes da extração",
            len(de_origem_bloqueada),
        )
    if sem_origem_identificada:
        logger.info(
            "%d vagas sem origem identificada ficaram de fora antes da extração",
            len(sem_origem_identificada),
        )
    incompleta_pela_origem = descarte_sem_origem_generalizado(sem_origem_identificada, enriquecidas)
    if incompleta_pela_origem:
        logger.warning(
            "A maioria das vagas que exigem origem ficou sem ela (%d); "
            "a coleta conta como incompleta",
            len(sem_origem_identificada),
        )
        incompleta = True
    de_pagina_nao_lida = [vaga for vaga in sem_origem_identificada if vaga.origem is None]
    logger.info(
        "%d vagas coletadas, %d únicas, %d candidatas de algum perfil, %d usuários",
        len(coletadas),
        len(unicas),
        len(candidatas),
        len(usuarios),
    )
    extracoes, balanco, dias_sem_extracao = obter_extracoes(
        extrator, repositorio, candidatas, parametros.modelo, agora
    )
    enviadas_por_usuario: dict[UUID, list[Recomendacao]] = {}
    revalidacao = RevalidacaoDeDestinatarios(repositorio)
    erros_inesperados: set[UUID] = set()
    registro = RegistroDasEntregas()
    for usuario in usuarios:
        try:
            selecionadas = atender_usuario(
                usuario,
                unicas,
                extracoes,
                dias_sem_extracao,
                notificador,
                repositorio,
                parametros,
                agora,
                pontuador,
                revalidacao,
                registro,
                incompleta
                or perdeu_vaga_de_pagina_nao_lida(usuario, de_pagina_nao_lida, repositorio),
            )
        except Exception:
            erros_inesperados.add(usuario.id)
            registro.mensagem_perdida(usuario)
            logger.exception(
                "usuário %s ficou sem mensagem por erro inesperado", trecho_do_id(usuario.id)
            )
            continue
        if selecionadas is not None:
            enviadas_por_usuario[usuario.id] = selecionadas
    perguntas = perguntar_sobre_as_aberturas_de_ontem(
        [
            usuario
            for usuario in usuarios
            if usuario.id
            not in registro.sem_mensagem_por_falha
            | registro.recusaram_a_mensagem
            | revalidacao.falhas
        ],
        notificador,
        repositorio,
        data_local(agora),
    )
    return ResumoDaExecucao(
        usuarios=len(usuarios),
        usuarios_com_falha_de_revalidacao=len(revalidacao.falhas),
        usuarios_sem_entrega_por_falha_de_revalidacao=len(
            revalidacao.falhas - enviadas_por_usuario.keys()
        ),
        usuarios_sem_entrega_por_erro_inesperado=len(erros_inesperados),
        usuarios_com_mensagem=len(registro.com_mensagem),
        usuarios_sem_mensagem_por_falha=len(
            (registro.sem_mensagem_por_falha | revalidacao.falhas) - registro.com_mensagem
        ),
        mensagens_seguradas_por_falta_de_extracao=len(registro.seguradas_por_falta_de_extracao),
        mensagens_seguradas_pela_coleta_incompleta=len(registro.seguradas_pela_coleta_incompleta),
        usuarios_com_envio_nao_gravado=len(registro.com_envio_nao_gravado),
        usuarios_ja_atendidos_hoje=len(registro.ja_atendidos_hoje),
        usuarios_que_recusaram_a_mensagem=sorted(registro.recusaram_a_mensagem),
        usuarios_pausados_por_recusa=sorted(registro.pausados_por_recusa),
        falhas_de_limpeza=falhas_de_limpeza,
        vagas_coletadas=len(coletadas),
        vagas_unicas=len(unicas),
        vagas_candidatas=len(candidatas),
        vagas_extraidas_agora=balanco.extraidas_agora,
        vagas_sem_extracao=balanco.sem_extracao,
        extracoes_nao_gravadas=balanco.nao_gravadas,
        vagas_de_origem_bloqueada=len(de_origem_bloqueada),
        vagas_sem_origem_identificada=len(sem_origem_identificada),
        coleta_incompleta_pela_origem=incompleta_pela_origem,
        paginas_de_anuncio_lidas=len(origens_lidas),
        paginas_de_anuncio_sem_origem=sum(not origem.identificada() for origem in origens_lidas),
        pares_do_prefiltro=len(unicas) * len(usuarios),
        descartes_do_prefiltro=contar_por_motivo(descartes_do_prefiltro(unicas, usuarios)),
        perguntas_do_dia_seguinte=len(perguntas.enviadas),
        perguntas_do_dia_seguinte_com_falha=len(perguntas.com_falha),
        enviadas_por_usuario=enviadas_por_usuario,
    )


def perguntar_sobre_as_aberturas_de_ontem(
    usuarios: list[Usuario],
    notificador: Notificador,
    repositorio: Repositorio,
    hoje: date,
) -> RegistroDasPerguntas:
    registro = RegistroDasPerguntas()
    for usuario in usuarios:
        try:
            if perguntar_sobre_a_abertura_de_ontem(usuario, notificador, repositorio, hoje):
                registro.enviadas.add(usuario.id)
        except (ErroDeNotificacao, ErroDeArmazenamento) as erro:
            registro.com_falha.add(usuario.id)
            logger.warning(
                "usuário %s ficou sem a pergunta do dia seguinte: %s",
                trecho_do_id(usuario.id),
                erro,
            )
        except Exception:
            registro.com_falha.add(usuario.id)
            logger.exception(
                "usuário %s ficou sem a pergunta do dia seguinte", trecho_do_id(usuario.id)
            )
    return registro


def perguntar_sobre_a_abertura_de_ontem(
    usuario: Usuario, notificador: Notificador, repositorio: Repositorio, hoje: date
) -> bool:
    abertura = repositorio.abertura_sem_resposta(usuario, hoje)
    if abertura is None or not repositorio.pode_entregar(usuario):
        return False
    if not repositorio.reservar_pergunta_do_dia_seguinte(usuario, abertura):
        return False
    try:
        notificador.enviar_pergunta(usuario.chat_id, formatar_pergunta_do_dia_seguinte(abertura))
    except Exception:
        liberar_a_pergunta(repositorio, usuario, abertura)
        raise
    return True


def liberar_a_pergunta(
    repositorio: Repositorio, usuario: Usuario, abertura: AberturaSemResposta
) -> None:
    try:
        repositorio.liberar_pergunta_do_dia_seguinte(usuario, abertura)
    except ErroDeArmazenamento as erro:
        logger.warning(
            "usuário %s: a pergunta não saiu e a reserva ficou, então não volta hoje: %s",
            trecho_do_id(usuario.id),
            erro,
        )


def sem_vagas_encerradas(vagas: list[Vaga], repositorio: Repositorio) -> list[Vaga]:
    try:
        encerradas = repositorio.vagas_encerradas()
    except ErroDeArmazenamento as erro:
        logger.warning("vagas marcadas como encerradas não puderam ser lidas: %s", erro)
        return vagas
    chaves_encerradas = {vaga.chave() for vaga in encerradas}
    abertas = remover_republicacoes_de(
        [vaga for vaga in vagas if vaga.chave() not in chaves_encerradas],
        encerradas,
        republicacao_da_mesma_empresa,
    )
    if len(abertas) < len(vagas):
        logger.info("%d vagas marcadas como encerradas ficaram de fora", len(vagas) - len(abertas))
    return abertas


def origens_lidas_no_enriquecimento(antes: list[Vaga], depois: list[Vaga]) -> list[OrigemDoAnuncio]:
    ja_tinham_origem = {vaga.chave() for vaga in antes if vaga.origem is not None}
    return [
        vaga.origem
        for vaga in depois
        if vaga.origem is not None and vaga.chave() not in ja_tinham_origem
    ]


def sem_as_vagas(vagas: list[Vaga], retiradas: list[Vaga]) -> list[Vaga]:
    chaves_retiradas = {vaga.chave() for vaga in retiradas}
    return [vaga for vaga in vagas if vaga.chave() not in chaves_retiradas]


def substituir_enriquecidas(unicas: list[Vaga], candidatas: list[Vaga]) -> list[Vaga]:
    por_chave = {vaga.chave(): vaga for vaga in candidatas}
    return [por_chave.get(vaga.chave(), vaga) for vaga in unicas]


def apagar_contas_no_prazo(repositorio: Repositorio, dias_de_carencia: int) -> str | None:
    try:
        apagadas = repositorio.apagar_contas_excluidas(dias_de_carencia)
    except ErroDeArmazenamento as erro:
        logger.warning("contas excluídas não foram apagadas: %s", erro)
        return f"contas excluídas: {erro}"
    if apagadas:
        logger.info("%d contas apagadas após %d dias de carência", apagadas, dias_de_carencia)
    return None


def apagar_cadastros_nao_confirmados(repositorio: Repositorio) -> str | None:
    try:
        cadastros = repositorio.apagar_cadastros_pendentes(DIAS_ATE_APAGAR_CADASTRO_PENDENTE)
        contas = repositorio.apagar_contas_nao_confirmadas(DIAS_ATE_APAGAR_CONTA_NAO_CONFIRMADA)
    except ErroDeArmazenamento as erro:
        logger.warning("cadastros não confirmados não foram apagados: %s", erro)
        return f"cadastros não confirmados: {erro}"
    if cadastros or contas:
        logger.info(
            "%d cadastros pendentes e %d contas sem e-mail confirmado apagados no prazo",
            cadastros,
            contas,
        )
    return None


def com_areas_recusadas(usuario: Usuario, recusas: RecusasDoUsuario) -> Usuario:
    escolhidas = set(usuario.perfil.areas_de_interesse)
    recusadas = [area for area in recusas.areas if area not in escolhidas]
    if not recusadas:
        return usuario
    perfil = usuario.perfil.model_copy(update={"areas_recusadas": recusadas})
    return usuario.model_copy(update={"perfil": perfil})


def selecionar_usuarios(usuarios: list[Usuario], apenas_o_perfil: UUID | None) -> list[Usuario]:
    if apenas_o_perfil is None:
        return usuarios
    escolhidos = [usuario for usuario in usuarios if usuario.id == apenas_o_perfil]
    if not escolhidos:
        logger.warning(
            "perfil %s não está ativo ou não tem Telegram vinculado", trecho_do_id(apenas_o_perfil)
        )
    return escolhidos


def candidatas_de_algum_perfil(
    vagas: list[Vaga], usuarios: list[Usuario], repositorio: Repositorio
) -> list[Vaga]:
    candidatas_por_usuario = [
        candidatas_do_usuario(vagas, usuario, repositorio) for usuario in usuarios
    ]
    aprovadas: dict[ChaveDaVaga, Vaga] = {}
    for rodada in zip_longest(*candidatas_por_usuario):
        for vaga in rodada:
            if vaga is not None:
                aprovadas.setdefault(vaga.chave(), vaga)
    return list(aprovadas.values())


def candidatas_do_usuario(
    vagas: list[Vaga], usuario: Usuario, repositorio: Repositorio
) -> list[Vaga]:
    ja_enviadas = ids_ja_enviadas_ou_nenhum(repositorio, usuario)
    return [vaga for vaga in filtrar(vagas, usuario.perfil) if vaga.chave() not in ja_enviadas]


def perdeu_vaga_de_pagina_nao_lida(
    usuario: Usuario, de_pagina_nao_lida: list[Vaga], repositorio: Repositorio
) -> bool:
    return bool(de_pagina_nao_lida) and bool(
        candidatas_do_usuario(de_pagina_nao_lida, usuario, repositorio)
    )


def ids_ja_enviadas_ou_nenhum(repositorio: Repositorio, usuario: Usuario) -> set[tuple[str, str]]:
    try:
        return repositorio.ids_ja_enviadas(usuario)
    except ErroDeArmazenamento as erro:
        logger.warning(
            "envios do usuário %s não puderam ser lidos: %s", trecho_do_id(usuario.id), erro
        )
        return set()


class BalancoDaExtracao(BaseModel):
    extraidas_agora: int = 0
    sem_extracao: int = 0
    nao_gravadas: int = 0


def obter_extracoes(
    extrator: ExtratorDeVagas,
    repositorio: Repositorio,
    candidatas: list[Vaga],
    modelo: str,
    agora: datetime,
) -> tuple[dict[ChaveDaVaga, ExtracaoDaVaga], BalancoDaExtracao, DiasSemExtracao]:
    try:
        extracoes = dict(repositorio.extracoes_existentes(candidatas, modelo))
    except ErroDeArmazenamento as erro:
        logger.warning("extrações guardadas não puderam ser lidas: %s", erro)
        extracoes = {}
    pendentes = [
        vaga
        for vaga in candidatas
        if vaga.chave() not in extracoes or extracoes[vaga.chave()].leu_menos_que(vaga)
    ]
    logger.info(
        "%d extrações reaproveitadas, %d vagas a extrair, %d porque a descrição completa chegou",
        len(candidatas) - len(pendentes),
        len(pendentes),
        sum(vaga.chave() in extracoes for vaga in pendentes),
    )
    novas = extrator.extrair(pendentes)
    vagas_por_identidade = {vaga.identidade(): vaga for vaga in pendentes}
    guardadas = []
    for extracao in novas:
        vaga = vagas_por_identidade.pop(extracao.id_vaga, None)
        if vaga is None:
            logger.warning(
                "extração descartada: o id %s não é de nenhuma vaga ainda pendente",
                extracao.id_vaga,
            )
            continue
        extracao = extracao.model_copy(update={"descricao_completa": vaga.descricao_completa})
        extracoes[vaga.chave()] = extracao
        guardadas.append((vaga, extracao))
    nao_gravadas = 0
    try:
        repositorio.guardar_extracoes(guardadas, modelo)
    except ErroDeArmazenamento as erro:
        nao_gravadas = len(guardadas)
        logger.warning("extrações não foram gravadas: %s", erro)
    ainda_sem_extracao = [vaga for vaga in pendentes if vaga.chave() not in extracoes]
    if ainda_sem_extracao:
        logger.warning(
            "%d de %d vagas pendentes ficaram sem extração",
            len(ainda_sem_extracao),
            len(pendentes),
        )
    dias_sem_extracao = registrar_dias_sem_extracao(repositorio, ainda_sem_extracao, agora)
    return (
        extracoes,
        BalancoDaExtracao(
            extraidas_agora=len(guardadas),
            sem_extracao=len(ainda_sem_extracao),
            nao_gravadas=nao_gravadas,
        ),
        dias_sem_extracao,
    )


def registrar_dias_sem_extracao(
    repositorio: Repositorio, vagas: list[Vaga], agora: datetime
) -> DiasSemExtracao:
    if not vagas:
        return {}
    try:
        return repositorio.registrar_vagas_sem_extracao(vagas, data_local(agora))
    except ErroDeArmazenamento as erro:
        logger.warning("dias sem extração não foram registrados: %s", erro)
        return {}


def atender_usuario(
    usuario: Usuario,
    vagas: list[Vaga],
    extracoes: dict[ChaveDaVaga, ExtracaoDaVaga],
    dias_sem_extracao: DiasSemExtracao,
    notificador: Notificador,
    repositorio: Repositorio,
    parametros: ParametrosDaExecucao,
    agora: datetime,
    pontuador: Pontuador,
    revalidacao: RevalidacaoDeDestinatarios,
    registro: RegistroDasEntregas,
    coleta_incompleta: bool = False,
) -> list[Recomendacao] | None:
    try:
        repositorio.travar_atendimento(usuario)
    except ErroDeArmazenamento as erro:
        logger.warning("usuário %s ficou sem mensagem: %s", trecho_do_id(usuario.id), erro)
        registro.mensagem_perdida(usuario)
        return None
    try:
        return atender_usuario_travado(
            usuario,
            vagas,
            extracoes,
            dias_sem_extracao,
            notificador,
            repositorio,
            parametros,
            agora,
            pontuador,
            revalidacao,
            registro,
            coleta_incompleta,
        )
    except ErroDeArmazenamento as erro:
        logger.warning("usuário %s ficou sem mensagem: %s", trecho_do_id(usuario.id), erro)
        registro.mensagem_perdida(usuario)
        return None
    finally:
        repositorio.liberar_atendimento(usuario)


def atender_usuario_travado(
    usuario: Usuario,
    vagas: list[Vaga],
    extracoes: dict[ChaveDaVaga, ExtracaoDaVaga],
    dias_sem_extracao: DiasSemExtracao,
    notificador: Notificador,
    repositorio: Repositorio,
    parametros: ParametrosDaExecucao,
    agora: datetime,
    pontuador: Pontuador,
    revalidacao: RevalidacaoDeDestinatarios,
    registro: RegistroDasEntregas,
    coleta_incompleta: bool = False,
) -> list[Recomendacao] | None:
    if repositorio.atendido_no_dia(usuario, data_local(agora)):
        logger.info("usuário %s já foi atendido hoje e ficou de fora", trecho_do_id(usuario.id))
        registro.ja_atendido_hoje(usuario)
        return None
    ja_enviadas = repositorio.ids_ja_enviadas(usuario)
    recusas = repositorio.recusas_do_usuario(usuario)
    usuario = com_areas_recusadas(usuario, recusas)
    candidatas = [
        vaga for vaga in filtrar(vagas, usuario.perfil) if vaga.chave() not in ja_enviadas
    ]
    candidatas = remover_republicacoes_de(
        candidatas,
        repositorio.vagas_enviadas_recentemente(usuario) + recusas.vagas_que_nao_voltam,
    )
    novas = aplicar_regras_objetivas(
        pontuador(candidatas, extracoes, usuario.perfil), usuario.perfil
    )
    sem_extracao = len(candidatas) - len(novas)
    selecionadas = selecionar(novas, parametros.quantidade, parametros.nota_minima)
    logger.info(
        "usuário %s: %d candidatas, %d avaliadas agora, %d enviadas",
        trecho_do_id(usuario.id),
        len(candidatas),
        len(novas),
        len(selecionadas),
    )
    if not revalidacao.permite(usuario):
        return None
    gravar_avaliacoes(repositorio, usuario, novas, parametros.modelo)
    if not selecionadas and falta_de_extracao_segura_a_mensagem(
        candidatas, novas, dias_sem_extracao
    ):
        logger.warning(
            "usuário %s ficou sem mensagem: %d das %d vagas pendentes estão sem extração",
            trecho_do_id(usuario.id),
            sem_extracao,
            len(candidatas),
        )
        registro.mensagem_segurada_por_falta_de_extracao(usuario)
        return None
    if not selecionadas and coleta_incompleta:
        logger.warning(
            "usuário %s ficou sem mensagem: a coleta de hoje veio incompleta",
            trecho_do_id(usuario.id),
        )
        registro.mensagem_segurada_pela_coleta_incompleta(usuario)
        return None
    if not selecionadas:
        selecionadas = selecionar_da_reserva(
            novas, extracoes, usuario, parametros, pontuador, repositorio
        )
    if not selecionadas:
        if avisar_que_nao_houve_vaga(
            notificador, repositorio, usuario, parametros, agora, revalidacao, registro
        ):
            registrar_atendimento(repositorio, usuario, data_local(agora))
        return None
    if not revalidacao.permite(usuario):
        return None
    pergunta = formatar_pergunta_de_feedback(selecionadas)
    pergunta.texto = (
        formatar_mensagem(selecionadas, agora, parametros.url_de_rastreio) + "\n\n" + pergunta.texto
    )
    try:
        notificador.enviar_pergunta(usuario.chat_id, pergunta)
    except ErroDeNotificacao as erro:
        entregues = recomendacoes_entregues(pergunta.texto, selecionadas, erro.partes_entregues)
        logger.warning(
            "usuário %s recebeu %d das %d vagas: %s",
            trecho_do_id(usuario.id),
            len(entregues),
            len(selecionadas),
            erro,
        )
        pausar_se_o_destinatario_recusou(
            repositorio, usuario, erro, parametros.falhas_ate_pausar, registro
        )
        if not entregues:
            if isinstance(erro, DestinatarioRecusouAMensagem):
                registrar_atendimento(repositorio, usuario, data_local(agora))
            else:
                registro.mensagem_perdida(usuario)
            return None
        gravar_envios(repositorio, usuario, entregues, registro)
        registrar_atendimento(repositorio, usuario, data_local(agora))
        registro.mensagem_entregue(usuario)
        return entregues
    gravar_envios(repositorio, usuario, selecionadas, registro)
    registrar_atendimento(repositorio, usuario, data_local(agora))
    registro.mensagem_entregue(usuario)
    return selecionadas


def falta_de_extracao_segura_a_mensagem(
    candidatas: list[Vaga], avaliadas: list[ResultadoMatch], dias_sem_extracao: DiasSemExtracao
) -> bool:
    if dias_sem_extracao is None:
        return False
    chaves_avaliadas = {resultado.vaga.chave() for resultado in avaliadas}
    return any(
        dias_sem_extracao.get(vaga.chave(), 0) < DIAS_SEM_EXTRACAO_ATE_SOLTAR_A_MENSAGEM
        for vaga in candidatas
        if vaga.chave() not in chaves_avaliadas
    )


def recomendacoes_entregues(
    texto: str, selecionadas: list[Recomendacao], partes_entregues: int
) -> list[Recomendacao]:
    if partes_entregues <= 0:
        return []
    grupos = recomendacoes_por_parte(dividir_em_mensagens(texto), selecionadas)
    return [recomendacao for grupo in grupos[:partes_entregues] for recomendacao in grupo]


def gravar_envios(
    repositorio: Repositorio,
    usuario: Usuario,
    entregues: list[Recomendacao],
    registro: RegistroDasEntregas,
) -> None:
    try:
        repositorio.registrar_envios(usuario, entregues)
    except ErroDeArmazenamento as erro:
        registro.envio_nao_gravado(usuario)
        logger.warning(
            "usuário %s: mensagem enviada, mas o envio não foi gravado: %s",
            trecho_do_id(usuario.id),
            erro,
        )


def selecionar_da_reserva(
    novas: list[ResultadoMatch],
    extracoes: dict[ChaveDaVaga, ExtracaoDaVaga],
    usuario: Usuario,
    parametros: ParametrosDaExecucao,
    pontuador: Pontuador,
    repositorio: Repositorio,
) -> list[Recomendacao]:
    reserva = reserva_fora_das_areas_de_interesse(novas, extracoes, usuario.perfil, pontuador)
    quantidade = min(QUANTIDADE_DA_RESERVA, parametros.quantidade)
    selecionadas = selecionar(reserva, quantidade, parametros.nota_minima)
    if selecionadas:
        logger.info(
            "usuário %s: %d vagas pela reserva do dia vazio",
            trecho_do_id(usuario.id),
            len(selecionadas),
        )
        gravar_avaliacoes(
            repositorio,
            usuario,
            [recomendacao.resultado for recomendacao in selecionadas],
            parametros.modelo,
        )
    return selecionadas


def gravar_avaliacoes(
    repositorio: Repositorio, usuario: Usuario, novas: list[ResultadoMatch], modelo: str
) -> None:
    try:
        repositorio.guardar_avaliacoes(usuario, novas, modelo)
    except ErroDeArmazenamento as erro:
        logger.warning(
            "usuário %s: avaliações não foram gravadas: %s", trecho_do_id(usuario.id), erro
        )


def registrar_atendimento(repositorio: Repositorio, usuario: Usuario, dia: date) -> None:
    try:
        repositorio.marcar_entregas_imediatas_atendidas([usuario.id])
    except ErroDeArmazenamento as erro:
        logger.warning(
            "usuário %s: entrega imediata não foi marcada como atendida: %s",
            trecho_do_id(usuario.id),
            erro,
        )
    try:
        repositorio.marcar_atendidos_no_dia([usuario.id], dia)
    except ErroDeArmazenamento as erro:
        logger.warning(
            "usuário %s: o dia do atendimento não foi marcado e outro diário hoje o atenderia "
            "de novo: %s",
            trecho_do_id(usuario.id),
            erro,
        )


def avisar_que_nao_houve_vaga(
    notificador: Notificador,
    repositorio: Repositorio,
    usuario: Usuario,
    parametros: ParametrosDaExecucao,
    agora: datetime,
    revalidacao: RevalidacaoDeDestinatarios,
    registro: RegistroDasEntregas,
) -> bool:
    dias = dias_de_silencio_a_relatar(usuario, agora, parametros.dias_de_silencio_ate_avisar)
    if not revalidacao.permite(usuario):
        return False
    try:
        notificador.enviar(usuario.chat_id, formatar_mensagem_sem_vagas(agora, dias))
    except ErroDeNotificacao as erro:
        logger.warning("usuário %s ficou sem a mensagem do dia: %s", trecho_do_id(usuario.id), erro)
        pausar_se_o_destinatario_recusou(
            repositorio, usuario, erro, parametros.falhas_ate_pausar, registro
        )
        if not isinstance(erro, DestinatarioRecusouAMensagem):
            registro.mensagem_perdida(usuario)
            return False
        return True
    registro.mensagem_entregue(usuario)
    zerar_falhas_de_envio(repositorio, usuario)
    if dias is not None:
        registrar_silencio_avisado(repositorio, usuario, dias)
    return True


def zerar_falhas_de_envio(repositorio: Repositorio, usuario: Usuario) -> None:
    try:
        repositorio.zerar_falhas_de_envio(usuario)
    except ErroDeArmazenamento as erro:
        logger.warning(
            "usuário %s: as falhas de envio não foram zeradas: %s", trecho_do_id(usuario.id), erro
        )


def registrar_silencio_avisado(repositorio: Repositorio, usuario: Usuario, dias: int) -> None:
    logger.info("usuário %s avisado de %d dias sem recomendação", trecho_do_id(usuario.id), dias)
    try:
        repositorio.registrar_aviso_de_silencio(usuario)
    except ErroDeArmazenamento as erro:
        logger.warning(
            "usuário %s: aviso de silêncio não foi gravado: %s", trecho_do_id(usuario.id), erro
        )


def dias_de_silencio_a_relatar(usuario: Usuario, agora: datetime, limite: int) -> int | None:
    if not silencio_prolongado(usuario, agora, limite):
        return None
    return (agora - usuario.sem_recomendacao_desde).days


def silencio_prolongado(usuario: Usuario, agora: datetime, dias: int) -> bool:
    if usuario.sem_recomendacao_desde is None:
        return False
    limite = agora - timedelta(days=dias)
    if usuario.sem_recomendacao_desde > limite:
        return False
    return usuario.silencio_avisado_em is None or usuario.silencio_avisado_em <= limite


def pausar_se_o_destinatario_recusou(
    repositorio: Repositorio,
    usuario: Usuario,
    erro: ErroDeNotificacao,
    falhas_ate_pausar: int,
    registro: RegistroDasEntregas,
) -> None:
    if not isinstance(erro, DestinatarioRecusouAMensagem):
        logger.info(
            "falha temporária de entrega do usuário %s não conta para a pausa",
            trecho_do_id(usuario.id),
        )
        return
    registro.destinatario_recusou(usuario)
    pausar_apos_falhas_seguidas(repositorio, usuario, falhas_ate_pausar, registro)


def pausar_apos_falhas_seguidas(
    repositorio: Repositorio,
    usuario: Usuario,
    falhas_ate_pausar: int,
    registro: RegistroDasEntregas,
) -> None:
    try:
        falhas = repositorio.registrar_falha_de_envio(usuario)
        if falhas < falhas_ate_pausar:
            return
        repositorio.pausar(usuario)
    except ErroDeArmazenamento as erro:
        logger.warning(
            "usuário %s: falha de envio não registrada: %s", trecho_do_id(usuario.id), erro
        )
        return
    registro.pausado_por_recusa(usuario)
    logger.warning(
        "usuário %s pausado após %d falhas seguidas de envio", trecho_do_id(usuario.id), falhas
    )


def selecionar(
    resultados: list[ResultadoMatch], quantidade: int, nota_minima: int
) -> list[Recomendacao]:
    aprovados = [resultado for resultado in resultados if resultado.nota >= nota_minima]
    return [Recomendacao(resultado=resultado) for resultado in ranquear(aprovados)[:quantidade]]


def ranquear(resultados: list[ResultadoMatch]) -> list[ResultadoMatch]:
    return sorted(resultados, key=ResultadoMatch.criterio_de_ranking, reverse=True)
