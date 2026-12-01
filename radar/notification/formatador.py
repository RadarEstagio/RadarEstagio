import re
from datetime import datetime
from html import escape
from urllib.parse import urlsplit
from uuid import UUID

from radar.domain.datas import data_de_publicacao, data_local
from radar.domain.identificadores import trecho_do_id
from radar.domain.models import (
    AberturaSemResposta,
    BotaoDeFeedback,
    EventosDoSite,
    PerguntaDeFeedback,
    Recomendacao,
    Vaga,
)

LIMITE_DE_CARACTERES_DO_TELEGRAM = 4096
MAXIMO_DE_PONTOS_EXIBIDOS = 3
LIMITE_DO_TITULO = 120
LIMITE_DA_EMPRESA = 80
LIMITE_DA_LOCALIZACAO = 80
LIMITE_DO_REQUISITO = 60
LIMITE_DO_PONTO = 80
LIMITE_DO_AVISO = 120
LIMITE_DO_ALERTA = 160
RETICENCIAS = "…"
PADRAO_ENTIDADE_INCOMPLETA = re.compile(r"&[#a-zA-Z0-9]*$")
PADRAO_DE_ESPACOS = re.compile(r"\s+")
MAXIMO_DE_REQUISITOS_EXIBIDOS = 8
MAXIMO_DE_PERFIS_NOMEADOS = 10
SEPARADOR_ENTRE_VAGAS = "\n\n───────────────\n\n"
PARAMETRO_DO_TOKEN = "t"
PREFIXO_DE_SUBDOMINIO_IGNORADO = "www."
NUMEROS_POR_LINHA = 5
ACAO_DE_RECUSA = "feedback"
ACAO_DE_CANDIDATURA = "candidatei"
ACAO_DE_NAO_SERVIU = "nao_serviu"
ACAO_DE_AINDA_VOU_VER = "ainda_vou_ver"
FONTE_ADZUNA = "adzuna"
URL_DA_ADZUNA = "https://www.adzuna.com.br"
PROPORCAO_DE_ALERTA_DA_COTA = 0.8
PROPORCAO_DE_ALERTA_DO_BANCO = 0.7
PROPORCAO_DE_ALERTA_DAS_PAGINAS_SEM_ORIGEM = 0.5
BYTES_POR_MEGABYTE = 1024 * 1024
ATRIBUICAO_DA_ADZUNA = f'<a href="{URL_DA_ADZUNA}">Jobs</a> by <a href="{URL_DA_ADZUNA}">Adzuna</a>'
TEXTO_DA_PERGUNTA = "Deixe seu feedback 👇"
ROTULOS_MODALIDADE = {
    "remoto": "Remoto",
    "presencial": "Presencial",
    "hibrido": "Híbrido",
    "indiferente": "Indiferente",
}


def escapar_limitado(texto: str, limite: int) -> str:
    escapado = escape(PADRAO_DE_ESPACOS.sub(" ", texto).strip())
    if len(escapado) <= limite:
        return escapado
    cortado = PADRAO_ENTIDADE_INCOMPLETA.sub("", escapado[:limite])
    return cortado.rstrip() + RETICENCIAS


def ranquear(recomendacoes: list[Recomendacao]) -> list[Recomendacao]:
    return sorted(
        recomendacoes,
        key=lambda recomendacao: recomendacao.resultado.criterio_de_ranking(),
        reverse=True,
    )


def formatar_mensagem(
    recomendacoes: list[Recomendacao], momento: datetime, url_de_rastreio: str = ""
) -> str:
    ranqueadas = ranquear(recomendacoes)
    blocos = [
        formatar_vaga(posicao, recomendacao, url_de_rastreio)
        for posicao, recomendacao in enumerate(ranqueadas, start=1)
    ]
    return cabecalho(momento) + "\n\n" + SEPARADOR_ENTRE_VAGAS.join(blocos)


def formatar_pergunta_de_feedback(recomendacoes: list[Recomendacao]) -> PerguntaDeFeedback:
    ranqueadas = ranquear(recomendacoes)
    numeros = [
        BotaoDeFeedback(rotulo=str(posicao), dados=f"{ACAO_DE_RECUSA}:{recomendacao.token}")
        for posicao, recomendacao in enumerate(ranqueadas, start=1)
    ]
    linhas = [
        numeros[inicio : inicio + NUMEROS_POR_LINHA]
        for inicio in range(0, len(numeros), NUMEROS_POR_LINHA)
    ]
    return PerguntaDeFeedback(texto=TEXTO_DA_PERGUNTA, linhas_de_botoes=linhas)


def formatar_pergunta_do_dia_seguinte(abertura: AberturaSemResposta) -> PerguntaDeFeedback:
    titulo = escapar_limitado(abertura.titulo, LIMITE_DO_TITULO)
    empresa = escapar_limitado(abertura.empresa, LIMITE_DA_EMPRESA)
    return PerguntaDeFeedback(
        texto=f"Ontem você abriu <b>{titulo} — {empresa}</b>. E aí?",
        linhas_de_botoes=[
            [
                BotaoDeFeedback(
                    rotulo="Me candidatei", dados=f"{ACAO_DE_CANDIDATURA}:{abertura.token}"
                )
            ],
            [
                BotaoDeFeedback(
                    rotulo="Não serviu", dados=f"{ACAO_DE_NAO_SERVIU}:{abertura.token}"
                ),
                BotaoDeFeedback(
                    rotulo="Ainda vou ver", dados=f"{ACAO_DE_AINDA_VOU_VER}:{abertura.token}"
                ),
            ],
        ],
    )


def formatar_mensagem_sem_vagas(momento: datetime, dias_de_silencio: int | None = None) -> str:
    mensagem = (
        f"{cabecalho(momento)}\n\n"
        "Nenhuma vaga nova compatível com o seu perfil hoje.\n"
        "O Radar volta a procurar amanhã de manhã."
    )
    if dias_de_silencio is None:
        return mensagem
    return (
        f"{mensagem}\n\n"
        f"Já são {dias_de_silencio} dias sem nenhuma recomendação. "
        "Perfis presenciais restritos a uma cidade recebem menos vagas do que perfis "
        "que também aceitam remoto ou híbrido."
    )


def cabecalho(momento: datetime) -> str:
    return f"📡 <b>Radar de Estágio</b> — {data_local(momento):%d/%m/%Y}"


def formatar_milhar(numero: int) -> str:
    return f"{numero:,}".replace(",", ".")


def formatar_megabytes(quantidade_de_bytes: int) -> str:
    return f"{quantidade_de_bytes / BYTES_POR_MEGABYTE:.1f} MB".replace(".", ",")


def formatar_resumo_da_execucao(
    momento: datetime,
    usuarios: int,
    atendidos: int,
    vagas_enviadas: int,
    vagas_coletadas: int,
    requisicoes: int,
    falhas_de_revalidacao: int = 0,
    sem_entrega_por_revalidacao: int = 0,
    vagas_sem_extracao: int = 0,
    extracoes_nao_gravadas: int = 0,
    perfis_ilegiveis: int = 0,
    sem_entrega_por_erro_inesperado: int = 0,
    adzuna_hoje: int | None = None,
    adzuna_no_mes: int | None = None,
    adzuna_limite: int | None = None,
    adzuna_esgotada: bool = False,
    coletas_incompletas: dict[str, str] | None = None,
    eventos_do_site: EventosDoSite | None = None,
    banco_em_bytes: int | None = None,
    banco_limite: int | None = None,
    usuarios_sem_mensagem_por_falha: int = 0,
    mensagens_seguradas_por_falta_de_extracao: int = 0,
    mensagens_seguradas_pela_coleta_incompleta: int = 0,
    usuarios_com_envio_nao_gravado: int = 0,
    falhas_de_limpeza: list[str] | None = None,
    perguntas_do_dia_seguinte: int = 0,
    perguntas_do_dia_seguinte_com_falha: int = 0,
    ja_atendidos_hoje: int = 0,
    recusaram_a_mensagem: list[UUID] | None = None,
    pausados_por_recusa: list[UUID] | None = None,
    vagas_de_origem_bloqueada: int = 0,
    vagas_sem_origem_identificada: int = 0,
    coleta_incompleta_pela_origem: bool = False,
    paginas_de_anuncio_lidas: int = 0,
    paginas_de_anuncio_sem_origem: int = 0,
    paginas_de_anuncio_nao_lidas: int = 0,
    pares_do_prefiltro: int = 0,
    descartes_do_prefiltro: dict[str, int] | None = None,
    jooble_hoje: int | None = None,
    jooble_limite: int | None = None,
    jooble_esgotada: bool = False,
) -> str:
    linhas = [
        f"🛠️ <b>Radar — execução de {data_local(momento):%d/%m/%Y}</b>",
        f"Usuários ativos: {usuarios}",
        f"Receberam recomendação: {atendidos}",
        f"Vagas enviadas: {vagas_enviadas}",
        f"Vagas coletadas: {vagas_coletadas}",
        f"Requisições ao avaliador: {requisicoes}",
        f"Usuários com falha de revalidação: {falhas_de_revalidacao}",
        f"Sem entrega por falha de revalidação: {sem_entrega_por_revalidacao}",
        f"Perguntas do dia seguinte enviadas: {perguntas_do_dia_seguinte}",
    ]
    if ja_atendidos_hoje:
        linhas.append(f"Já atendidos hoje, fora desta execução: {ja_atendidos_hoje}")
    if pares_do_prefiltro:
        linhas.extend(linhas_do_prefiltro(pares_do_prefiltro, descartes_do_prefiltro or {}))
    if vagas_de_origem_bloqueada:
        linhas.append(f"Vagas descartadas por virem do emprego.pt: {vagas_de_origem_bloqueada}")
    if vagas_sem_origem_identificada:
        linhas.append(f"Vagas descartadas sem origem identificada: {vagas_sem_origem_identificada}")
    if coleta_incompleta_pela_origem:
        linhas.append(
            "⚠️ A maioria das vagas da Adzuna saiu sem origem identificada: "
            "a coleta contou como incompleta"
        )
    if paginas_de_anuncio_sem_origem > (
        PROPORCAO_DE_ALERTA_DAS_PAGINAS_SEM_ORIGEM * paginas_de_anuncio_lidas
    ):
        linhas.append(
            "⚠️ Páginas da Adzuna lidas sem origem identificada: "
            f"{paginas_de_anuncio_sem_origem} de {paginas_de_anuncio_lidas} "
            "(as vagas delas ficaram de fora; a leitura da origem pode ter quebrado)"
        )
    if paginas_de_anuncio_nao_lidas:
        linhas.append(
            f"⚠️ Páginas da Adzuna não lidas: {paginas_de_anuncio_nao_lidas} "
            "(as vagas delas ficaram de fora)"
        )
    if perfis_ilegiveis:
        linhas.append(f"⚠️ Perfis com dados inválidos, fora da execução: {perfis_ilegiveis}")
    if usuarios_sem_mensagem_por_falha:
        linhas.append(f"⚠️ Usuários sem mensagem por falha: {usuarios_sem_mensagem_por_falha}")
    if recusaram_a_mensagem:
        linhas.append(
            linha_dos_perfis(
                "Recusaram a mensagem (bot bloqueado ou conversa inexistente)",
                recusaram_a_mensagem,
            )
        )
    if pausados_por_recusa:
        linhas.append(linha_dos_perfis("Pausados por recusas seguidas", pausados_por_recusa))
    if mensagens_seguradas_por_falta_de_extracao:
        linhas.append(
            "⚠️ Mensagens seguradas por vaga sem extração: "
            f"{mensagens_seguradas_por_falta_de_extracao}"
        )
    if mensagens_seguradas_pela_coleta_incompleta:
        linhas.append(
            "⚠️ Mensagens seguradas pela coleta incompleta: "
            f"{mensagens_seguradas_pela_coleta_incompleta}"
        )
    if vagas_sem_extracao:
        linhas.append(f"⚠️ Vagas sem extração (cota ou avaliador fora): {vagas_sem_extracao}")
    if extracoes_nao_gravadas:
        linhas.append(f"⚠️ Extrações não gravadas no banco: {extracoes_nao_gravadas}")
    if sem_entrega_por_erro_inesperado:
        linhas.append(
            f"⚠️ Sem entrega por erro inesperado: {sem_entrega_por_erro_inesperado} "
            "(veja o traceback no log)"
        )
    if usuarios_com_envio_nao_gravado:
        linhas.append(f"⚠️ Usuários com envio não gravado: {usuarios_com_envio_nao_gravado}")
    if perguntas_do_dia_seguinte_com_falha:
        linhas.append(
            f"⚠️ Perguntas do dia seguinte com falha: {perguntas_do_dia_seguinte_com_falha}"
        )
    for falha in falhas_de_limpeza or []:
        linhas.append(f"⚠️ Limpeza de contas falhou: {escape(falha)}")
    if adzuna_hoje is not None and adzuna_no_mes is not None and adzuna_limite:
        linhas.append(
            f"Requisições à Adzuna: {formatar_milhar(adzuna_hoje)} hoje, "
            f"{formatar_milhar(adzuna_no_mes)} de {formatar_milhar(adzuna_limite)} no mês "
            f"({round(100 * adzuna_no_mes / adzuna_limite)}%)"
        )
        if adzuna_no_mes >= PROPORCAO_DE_ALERTA_DA_COTA * adzuna_limite:
            linhas.append(f"⚠️ Adzuna passou de {PROPORCAO_DE_ALERTA_DA_COTA:.0%} do limite mensal")
    if adzuna_esgotada:
        linhas.append("⚠️ Cota da Adzuna esgotada: a coleta parou antes do fim")
    if jooble_hoje is not None and jooble_limite:
        linhas.append(
            f"Requisições à Jooble: {formatar_milhar(jooble_hoje)} de "
            f"{formatar_milhar(jooble_limite)} hoje ({round(100 * jooble_hoje / jooble_limite)}%)"
        )
        if jooble_hoje >= PROPORCAO_DE_ALERTA_DA_COTA * jooble_limite:
            linhas.append(f"⚠️ Jooble passou de {PROPORCAO_DE_ALERTA_DA_COTA:.0%} do limite diário")
    if jooble_esgotada:
        linhas.append("⚠️ Cota da Jooble esgotada: a coleta parou antes do fim")
    for fonte, motivo in (coletas_incompletas or {}).items():
        linhas.append(f"⚠️ Coleta da {escape(rotulo_fonte(fonte))} incompleta: {escape(motivo)}")
    if eventos_do_site is not None:
        linhas.extend(linhas_dos_eventos_do_site(eventos_do_site))
    if banco_em_bytes is not None and banco_limite:
        linhas.extend(linhas_do_tamanho_do_banco(banco_em_bytes, banco_limite))
    return "\n".join(linhas)


def linhas_do_prefiltro(pares: int, descartes_por_motivo: dict[str, int]) -> list[str]:
    descartados = sum(descartes_por_motivo.values())
    return [
        f"Pré-filtro (vaga × perfil): {formatar_milhar(descartados)} de "
        f"{formatar_milhar(pares)} descartados",
        *(
            f"– {escape(motivo)}: {formatar_milhar(total)}"
            for motivo, total in descartes_por_motivo.items()
        ),
    ]


def linha_dos_perfis(rotulo: str, perfis: list[UUID]) -> str:
    nomeados = [trecho_do_id(perfil) for perfil in perfis[:MAXIMO_DE_PERFIS_NOMEADOS]]
    restantes = len(perfis) - len(nomeados)
    if restantes:
        nomeados.append(f"e mais {restantes}")
    return f"⚠️ {rotulo}: {len(perfis)} ({', '.join(nomeados)})"


def linhas_dos_eventos_do_site(eventos: EventosDoSite) -> list[str]:
    linhas = [
        f"Eventos do site nas últimas 24 h: {formatar_milhar(eventos.visitantes)} de visitantes, "
        f"{formatar_milhar(eventos.contas)} de contas"
    ]
    if eventos.horas_no_teto:
        horas = "1 hora" if eventos.horas_no_teto == 1 else f"{eventos.horas_no_teto} horas"
        linhas.append(f"⚠️ Eventos do site chegaram ao teto em {horas} das últimas 24 h")
    return linhas


def linhas_do_tamanho_do_banco(em_bytes: int, limite: int) -> list[str]:
    linhas = [
        f"Tamanho do banco: {formatar_megabytes(em_bytes)} de {formatar_megabytes(limite)} "
        f"({round(100 * em_bytes / limite)}%)"
    ]
    if em_bytes >= PROPORCAO_DE_ALERTA_DO_BANCO * limite:
        linhas.append(f"⚠️ Banco passou de {PROPORCAO_DE_ALERTA_DO_BANCO:.0%} do limite do plano")
    return linhas


def formatar_falha_da_execucao(momento: datetime, erro: str) -> str:
    return f"🛠️ <b>Radar — execução de {data_local(momento):%d/%m/%Y} falhou</b>\n{escape(erro)}"


def formatar_vaga(posicao: int, recomendacao: Recomendacao, url_de_rastreio: str = "") -> str:
    resultado = recomendacao.resultado
    vaga = resultado.vaga
    linhas = [
        f"<b>{posicao}. {escapar_limitado(vaga.titulo, LIMITE_DO_TITULO)}</b>"
        f" — {escapar_limitado(vaga.empresa, LIMITE_DA_EMPRESA)}",
        f"📍 {escapar_limitado(vaga.localizacao, LIMITE_DA_LOCALIZACAO)}"
        f" · {escape(rotulo_modalidade(vaga))}",
        f"🏷️ {rotulo_da_origem(vaga)}"
        f" · Publicada em {data_de_publicacao(vaga.publicada_em):%d/%m/%Y}",
        f"⭐ <b>Nota {resultado.nota}/100</b>",
    ]
    if resultado.requisitos_atendidos:
        linhas.append(
            f"✅ <b>Requisitos atendidos:</b> {formatar_requisitos(resultado.requisitos_atendidos)}"
        )
    if resultado.requisitos_nao_atendidos:
        linhas.append(
            "🔎 <b>Requisitos a conferir no seu perfil:</b> "
            f"{formatar_requisitos(resultado.requisitos_nao_atendidos)}"
        )
    if resultado.diferenciais_nao_atendidos:
        linhas.append(
            "✨ <b>Diferenciais que a vaga cita:</b> "
            f"{formatar_requisitos(resultado.diferenciais_nao_atendidos)}"
        )
    if (
        resultado.requisitos_tecnicos_analisados
        and vaga.descricao_completa
        and not resultado.requisitos_atendidos
        and not resultado.requisitos_nao_atendidos
    ):
        linhas.append("ℹ️ <b>Requisitos técnicos:</b> não informados na descrição")
    if resultado.pontos_a_favor:
        linhas.append(f"✅ {formatar_pontos(resultado.pontos_a_favor)}")
    if resultado.pontos_contra:
        linhas.append(f"❌ {formatar_pontos(resultado.pontos_contra)}")
    for aviso in resultado.avisos_objetivos:
        linhas.append(f"⚠️ {escapar_limitado(aviso, LIMITE_DO_AVISO)}")
    if resultado.alerta_pegadinha:
        linhas.append(f"⚠️ {escapar_limitado(resultado.alerta_pegadinha, LIMITE_DO_ALERTA)}")
    destino = url_de_abertura(recomendacao, url_de_rastreio)
    linhas.append(f'🔗 <a href="{escape(destino)}">Ver vaga em {escape(dominio_da_vaga(vaga))}</a>')
    return "\n".join(linhas)


def url_de_abertura(recomendacao: Recomendacao, url_de_rastreio: str) -> str:
    if not url_de_rastreio:
        return recomendacao.resultado.vaga.url
    return f"{url_de_rastreio}?{PARAMETRO_DO_TOKEN}={recomendacao.token}"


def dominio_da_vaga(vaga: Vaga) -> str:
    dominio = hostname_da_url(vaga.url) or vaga.fonte
    return dominio.removeprefix(PREFIXO_DE_SUBDOMINIO_IGNORADO)


def hostname_da_url(url: str) -> str:
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""


def rotulo_modalidade(vaga: Vaga) -> str:
    if vaga.modalidade is None:
        return "Modalidade não informada"
    return ROTULOS_MODALIDADE[vaga.modalidade.value]


def rotulo_da_origem(vaga: Vaga) -> str:
    if vaga.fonte == FONTE_ADZUNA:
        return ATRIBUICAO_DA_ADZUNA
    return f"Fonte: {escape(rotulo_fonte(vaga.fonte))}"


def rotulo_fonte(fonte: str) -> str:
    return fonte.replace("_", " ").title()


def formatar_pontos(pontos: list[str]) -> str:
    selecionados = pontos[:MAXIMO_DE_PONTOS_EXIBIDOS]
    return " · ".join(escapar_limitado(ponto, LIMITE_DO_PONTO) for ponto in selecionados)


def formatar_requisitos(requisitos: list[str]) -> str:
    exibidos = " · ".join(
        escapar_limitado(requisito, LIMITE_DO_REQUISITO)
        for requisito in requisitos[:MAXIMO_DE_REQUISITOS_EXIBIDOS]
    )
    ocultos = len(requisitos) - MAXIMO_DE_REQUISITOS_EXIBIDOS
    if ocultos <= 0:
        return exibidos
    return f"{exibidos} · e mais {ocultos}"


def recomendacoes_por_parte(
    partes: list[str], recomendacoes: list[Recomendacao]
) -> list[list[Recomendacao]]:
    ranqueadas = ranquear(recomendacoes)
    grupos = []
    inicio = 0
    for parte in partes:
        quantidade = parte.count(SEPARADOR_ENTRE_VAGAS) + 1
        grupos.append(ranqueadas[inicio : inicio + quantidade])
        inicio += quantidade
    return grupos


def dividir_em_mensagens(texto: str) -> list[str]:
    if len(texto) <= LIMITE_DE_CARACTERES_DO_TELEGRAM:
        return [texto]
    mensagens: list[str] = []
    atual = ""
    for bloco in texto.split(SEPARADOR_ENTRE_VAGAS):
        candidato = bloco if not atual else atual + SEPARADOR_ENTRE_VAGAS + bloco
        if len(candidato) > LIMITE_DE_CARACTERES_DO_TELEGRAM and atual:
            mensagens.append(atual)
            atual = bloco
        else:
            atual = candidato
    mensagens.append(atual)
    return mensagens
