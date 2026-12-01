import logging
from datetime import UTC, date, datetime, time, timedelta

from radar.collectors import jooble
from radar.collectors.adzuna import (
    FRASES_DE_TRABALHO_REMOTO,
    LIMITE_DE_PAGINAS_POR_REGIAO,
    CotaDaAdzuna,
    saldo_da_adzuna,
)
from radar.collectors.cota import CotaDeRequisicoes
from radar.collectors.factory import (
    alguem_aceita_trabalho_remoto,
    cidades_de_interesse,
    ha_curso_desconhecido,
    termos_de_interesse,
)
from radar.domain.models import Usuario, Vaga
from radar.domain.ports import ColetorDeVagas, RepositorioDeAvaliacoes
from radar.storage.errors import ErroDeArmazenamento

FONTE_ADZUNA = "adzuna"
FONTE_JOOBLE = jooble.FONTE
FONTE_DO_DIARIO = "adzuna:diario"
INICIO_DA_JANELA_DO_DIARIO_UTC = time(9, 23)
DIAS_DA_JANELA_SEMANAL = 7

logger = logging.getLogger(__name__)


def abrir_cota_da_adzuna(
    repositorio: RepositorioDeAvaliacoes, agora: datetime, reserva: int = 0
) -> CotaDaAdzuna:
    hoje = agora.date()
    try:
        usado_hoje = repositorio.requisicoes_da_fonte_desde(FONTE_ADZUNA, hoje)
        usado_na_semana = repositorio.requisicoes_da_fonte_desde(
            FONTE_ADZUNA, hoje - timedelta(days=DIAS_DA_JANELA_SEMANAL - 1)
        )
        usado_no_mes = repositorio.requisicoes_da_fonte_desde(FONTE_ADZUNA, hoje.replace(day=1))
    except ErroDeArmazenamento as erro:
        logger.warning("Uso da Adzuna não pôde ser lido; a coleta segue sem saldo: %s", erro)
        return CotaDaAdzuna()
    reserva_do_dia = 0 if not reserva or diario_ja_rodou(repositorio, hoje) else reserva
    return CotaDaAdzuna(
        saldo=saldo_da_adzuna(
            hoje=usado_hoje + reserva_do_dia,
            semana=usado_na_semana + reserva,
            mes=usado_no_mes + reserva,
        )
    )


def abrir_cota_da_jooble(
    repositorio: RepositorioDeAvaliacoes, agora: datetime, reserva: int = 0
) -> CotaDeRequisicoes:
    hoje = dia_em_utc(agora)
    try:
        usado_hoje = repositorio.requisicoes_da_fonte_desde(FONTE_JOOBLE, hoje)
    except ErroDeArmazenamento as erro:
        logger.warning("Uso da Jooble não pôde ser lido; a coleta segue sem saldo: %s", erro)
        return CotaDeRequisicoes()
    reserva_do_dia = 0 if not reserva or diario_ja_rodou(repositorio, hoje) else reserva
    return CotaDeRequisicoes(saldo=jooble.saldo_da_jooble(usado_hoje + reserva_do_dia))


def dia_em_utc(momento: datetime) -> date:
    return momento.astimezone(UTC).date()


def diario_ja_rodou(repositorio: RepositorioDeAvaliacoes, dia: date) -> bool:
    try:
        return repositorio.fonte_tem_registro_no_dia(FONTE_DO_DIARIO, dia)
    except ErroDeArmazenamento as erro:
        logger.warning("Registro do diário não pôde ser lido; a reserva do dia continua: %s", erro)
        return False


def reserva_do_diario(usuarios: list[Usuario]) -> int:
    regioes = 1 + len(cidades_de_interesse(usuarios))
    buscas = 2 if termos_de_interesse(usuarios) and ha_curso_desconhecido(usuarios) else 1
    remotas = len(FRASES_DE_TRABALHO_REMOTO) if alguem_aceita_trabalho_remoto(usuarios) else 0
    return LIMITE_DE_PAGINAS_POR_REGIAO * (regioes * buscas + remotas)


def reserva_do_diario_na_jooble(usuarios: list[Usuario]) -> int:
    regioes = 1 + len(cidades_de_interesse(usuarios))
    return jooble.LIMITE_DE_PAGINAS_POR_REGIAO * regioes


def registrar_uso_da_fonte(
    repositorio: RepositorioDeAvaliacoes, fonte: str, requisicoes: int, agora: datetime
) -> None:
    if not requisicoes:
        return
    try:
        repositorio.registrar_requisicoes_da_fonte(fonte, dia_em_utc(agora), requisicoes)
    except ErroDeArmazenamento as erro:
        logger.warning(
            "Uso da fonte %s não foi gravado (%d requisições): %s", fonte, requisicoes, erro
        )


def registrar_diario_da_adzuna(
    repositorio: RepositorioDeAvaliacoes, requisicoes: int, agora: datetime
) -> None:
    em_utc = agora.astimezone(UTC)
    if em_utc.time() < INICIO_DA_JANELA_DO_DIARIO_UTC:
        logger.info("Execução antes da janela do diário; a reserva do diário de hoje continua")
        return
    try:
        repositorio.registrar_requisicoes_da_fonte(FONTE_DO_DIARIO, em_utc.date(), requisicoes)
    except ErroDeArmazenamento as erro:
        logger.warning("O registro de que o diário rodou não foi gravado: %s", erro)


class ColetorComRegistroDeUso:
    def __init__(
        self,
        coletor: ColetorDeVagas,
        repositorio: RepositorioDeAvaliacoes,
        cota_de_cada_fonte: dict[str, CotaDeRequisicoes],
        agora: datetime,
    ) -> None:
        self._coletor = coletor
        self._repositorio = repositorio
        self._cota_de_cada_fonte = cota_de_cada_fonte
        self._agora = agora

    def coletar(self) -> list[Vaga]:
        antes = {fonte: cota.requisicoes for fonte, cota in self._cota_de_cada_fonte.items()}
        try:
            return self._coletor.coletar()
        finally:
            for fonte, cota in self._cota_de_cada_fonte.items():
                registrar_uso_da_fonte(
                    self._repositorio, fonte, cota.requisicoes - antes[fonte], self._agora
                )


def uso_da_adzuna(repositorio: RepositorioDeAvaliacoes, agora: datetime) -> tuple[int, int] | None:
    hoje = agora.date()
    try:
        return (
            repositorio.requisicoes_da_fonte_desde(FONTE_ADZUNA, hoje),
            repositorio.requisicoes_da_fonte_desde(FONTE_ADZUNA, hoje.replace(day=1)),
        )
    except ErroDeArmazenamento as erro:
        logger.warning("Uso da Adzuna não pôde ser lido para o resumo: %s", erro)
        return None


def uso_da_jooble(repositorio: RepositorioDeAvaliacoes, agora: datetime) -> int | None:
    try:
        return repositorio.requisicoes_da_fonte_desde(FONTE_JOOBLE, dia_em_utc(agora))
    except ErroDeArmazenamento as erro:
        logger.warning("Uso da Jooble não pôde ser lido para o resumo: %s", erro)
        return None
