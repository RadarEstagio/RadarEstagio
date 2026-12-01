import logging
import math
import time
from collections.abc import Callable, Iterable, Iterator

import httpx

from radar.collectors.cota import CotaDeRequisicoes, CotaEsgotada
from radar.collectors.errors import ColetaIncompleta, ErroDeColeta
from radar.collectors.tentativas import TENTATIVAS_POR_REQUISICAO, requisitar_com_tentativas
from radar.domain.models import Vaga
from radar.settings import Settings

URL_BUSCA = "https://api.adzuna.com/v1/api/jobs/br/search"
FONTE = "adzuna"
EMPRESA_NAO_INFORMADA = "Empresa não informada"
LOCALIZACAO_PADRAO = "Brasil"
TERMO_OBRIGATORIO = "estágio"
RESULTADOS_POR_PAGINA = 50
LIMITE_DE_PAGINAS_POR_REGIAO = 10
FRASES_DE_TRABALHO_REMOTO = ("home office", "100% remoto", "trabalho remoto")
POSICAO_DO_ESTADO = 2
POSICAO_DA_CIDADE = 3
TAMANHO_DO_RESUMO_DA_API = 500
LIMITE_POR_MINUTO = 25
LIMITE_POR_DIA = 250
LIMITE_POR_SEMANA = 1000
LIMITE_POR_MES = 2500

logger = logging.getLogger(__name__)


class CotaDaAdzuna(CotaDeRequisicoes):
    def __init__(
        self,
        saldo: float = math.inf,
        relogio: Callable[[], float] = time.monotonic,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(saldo, LIMITE_POR_MINUTO, relogio, esperar)


def saldo_da_adzuna(hoje: int, semana: int, mes: int) -> int:
    return max(0, min(LIMITE_POR_DIA - hoje, LIMITE_POR_SEMANA - semana, LIMITE_POR_MES - mes))


class ColetorAdzuna:
    def __init__(
        self,
        settings: Settings,
        cliente_http: httpx.Client,
        cidades: Iterable[str] = (),
        esperar: Callable[[float], None] = time.sleep,
        termos: Iterable[str] = (),
        busca_geral: bool = False,
        cota: CotaDaAdzuna | None = None,
        busca_remota: bool = False,
    ) -> None:
        self._settings = settings
        self._cliente_http = cliente_http
        self._cidades = tuple(cidades)
        self._esperar = esperar
        self._cota = cota if cota is not None else CotaDaAdzuna(esperar=esperar)
        dirigida = " ".join(termos)
        self._buscas = tuple(
            dict.fromkeys([dirigida] + ([""] if busca_geral or not dirigida else []))
        )
        self._frases_remotas = FRASES_DE_TRABALHO_REMOTO if busca_remota else ()

    def coletar(self) -> list[Vaga]:
        vagas_por_id: dict[str, Vaga] = {}
        try:
            for cidade in (*self._cidades, None):
                for termos in self._buscas:
                    self._guardar(self._buscar_regiao(cidade, termos), vagas_por_id)
        except CotaEsgotada:
            if not vagas_por_id:
                raise ErroDeColeta("Cota da Adzuna esgotada antes da primeira busca") from None
            logger.warning(
                "Cota da Adzuna esgotada; a coleta parou com %d vagas", len(vagas_por_id)
            )
            return list(vagas_por_id.values())
        except ErroDeColeta as erro:
            if not vagas_por_id:
                raise
            logger.warning(
                "Coleta da Adzuna interrompida com %d vagas: %s", len(vagas_por_id), erro
            )
            raise ColetaIncompleta(str(erro), list(vagas_por_id.values())) from erro
        self._buscar_vagas_remotas(vagas_por_id)
        return list(vagas_por_id.values())

    def _buscar_vagas_remotas(self, vagas_por_id: dict[str, Vaga]) -> None:
        for frase in self._frases_remotas:
            if not self._cota.tem_saldo(TENTATIVAS_POR_REQUISICAO):
                logger.warning("Busca remota da Adzuna pulada a partir de %r: sem saldo", frase)
                return
            try:
                self._guardar(self._buscar_regiao(None, self._buscas[0], frase), vagas_por_id)
            except (CotaEsgotada, ErroDeColeta) as erro:
                logger.warning(
                    "Busca remota da Adzuna por %r interrompida: %s",
                    frase,
                    str(erro) or "cota esgotada",
                )

    def _guardar(self, itens: Iterable[dict], vagas_por_id: dict[str, Vaga]) -> None:
        for item in itens:
            vaga = converter_ou_ignorar(item)
            if vaga is not None:
                vagas_por_id.setdefault(vaga.id_externo, vaga)

    def _buscar_regiao(
        self, cidade: str | None, termos: str, frase: str | None = None
    ) -> Iterator[dict]:
        for pagina in range(1, LIMITE_DE_PAGINAS_POR_REGIAO + 1):
            if frase and not self._cota.tem_saldo(TENTATIVAS_POR_REQUISICAO):
                return
            resultados = self._buscar_pagina(pagina, cidade, termos, frase)
            yield from resultados
            if len(resultados) < RESULTADOS_POR_PAGINA:
                break

    def _buscar_pagina(
        self, pagina: int, cidade: str | None, termos: str, frase: str | None
    ) -> list[dict]:
        resposta = requisitar_com_tentativas(
            "Adzuna",
            lambda: self._requisitar(pagina, cidade, termos, frase),
            self._esperar,
        )
        try:
            corpo = resposta.json()
        except ValueError:
            raise ErroDeColeta("Adzuna respondeu com corpo que não é JSON") from None
        resultados = corpo.get("results") if isinstance(corpo, dict) else None
        if not isinstance(resultados, list):
            raise ErroDeColeta("Adzuna respondeu sem a lista de vagas em results")
        return resultados

    def _requisitar(
        self, pagina: int, cidade: str | None, termos: str, frase: str | None
    ) -> httpx.Response:
        self._cota.reservar()
        return self._cliente_http.get(
            f"{URL_BUSCA}/{pagina}", params=self._parametros_da_busca(cidade, termos, frase)
        )

    def _parametros_da_busca(
        self, cidade: str | None, termos: str, frase: str | None
    ) -> dict[str, str | int]:
        parametros: dict[str, str | int] = {
            "app_id": self._settings.adzuna_app_id,
            "app_key": self._settings.adzuna_app_key,
            "what_and": TERMO_OBRIGATORIO,
            "max_days_old": self._settings.dias_recentes,
            "results_per_page": RESULTADOS_POR_PAGINA,
            "content-type": "application/json",
        }
        if termos:
            parametros["what_or"] = termos
        if cidade:
            parametros["where"] = cidade
        if frase:
            parametros["what_phrase"] = frase
        return parametros


def nome_exibido(campo: dict | None, padrao: str) -> str:
    nome = (campo or {}).get("display_name")
    return nome.strip() if nome and nome.strip() else padrao


def formatar_localizacao(campo: dict | None) -> str:
    area = (campo or {}).get("area") or []
    if len(area) > POSICAO_DA_CIDADE:
        return f"{area[POSICAO_DA_CIDADE]}, {area[POSICAO_DO_ESTADO]}"
    return nome_exibido(campo, LOCALIZACAO_PADRAO)


def converter_ou_ignorar(item: dict) -> Vaga | None:
    try:
        return converter_em_vaga(item)
    except (KeyError, TypeError, ValueError, AttributeError) as erro:
        identificador = item.get("id") if isinstance(item, dict) else None
        logger.warning(
            "Vaga da Adzuna ignorada por formato inesperado (id %s): %s: %s",
            identificador,
            type(erro).__name__,
            erro,
        )
        return None


def converter_em_vaga(item: dict) -> Vaga:
    descricao = item["description"]
    return Vaga(
        id_externo=str(item["id"]),
        fonte=FONTE,
        titulo=item["title"],
        empresa=nome_exibido(item.get("company"), EMPRESA_NAO_INFORMADA),
        localizacao=formatar_localizacao(item.get("location")),
        descricao=descricao,
        url=item["redirect_url"],
        publicada_em=item["created"],
        descricao_completa=not descricao_esta_truncada(descricao),
    )


def descricao_esta_truncada(descricao: str) -> bool:
    return len(descricao) >= TAMANHO_DO_RESUMO_DA_API or descricao.rstrip().endswith(("…", "..."))
