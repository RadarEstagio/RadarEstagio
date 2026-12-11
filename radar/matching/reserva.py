from collections.abc import Callable

from radar.domain.areas import AREA_DA_SUBAREA, COMPUTACAO, area_do_curso
from radar.domain.models import (
    ChaveDaVaga,
    ExtracaoDaVaga,
    NivelCompatibilidade,
    Perfil,
    ResultadoMatch,
    Vaga,
)
from radar.matching.avaliacoes import AVISO_FORA_DAS_AREAS_DE_INTERESSE
from radar.matching.compatibilidade import aceita_qualquer_curso, nivel_do_curso
from radar.matching.regras import aplicar_regras_objetivas

QUANTIDADE_DA_RESERVA = 3
AREAS_SEM_RESERVA = frozenset({COMPUTACAO})
AVISO_DA_RESERVA = (
    "Fora das áreas que você marcou: veio porque hoje nenhuma vaga delas passou na nota mínima"
)
AVISO_DA_RESERVA_SEM_AREA = (
    "Sem área identificada no anúncio: veio porque hoje nenhuma vaga das áreas que você marcou"
    " passou na nota mínima"
)


def reserva_fora_das_areas_de_interesse(
    avaliadas: list[ResultadoMatch],
    extracoes: dict[ChaveDaVaga, ExtracaoDaVaga],
    perfil: Perfil,
    pontuador: Callable[
        [list[Vaga], dict[ChaveDaVaga, ExtracaoDaVaga], Perfil], list[ResultadoMatch]
    ],
) -> list[ResultadoMatch]:
    area = area_do_curso(perfil.curso)
    if not perfil.areas_de_interesse or area is None or area in AREAS_SEM_RESERVA:
        return []
    fora = [
        resultado.vaga
        for resultado in avaliadas
        if entra_na_reserva(resultado, extracoes[resultado.vaga.chave()], perfil, area)
    ]
    if not fora:
        return []
    sem_areas = perfil.model_copy(update={"areas_de_interesse": []})
    reavaliadas = aplicar_regras_objetivas(pontuador(fora, extracoes, sem_areas), sem_areas)
    return [
        resultado.model_copy(
            update={
                "avisos_objetivos": [
                    aviso_da_reserva(extracoes[resultado.vaga.chave()]),
                    *resultado.avisos_objetivos,
                ]
            }
        )
        for resultado in reavaliadas
    ]


def entra_na_reserva(
    resultado: ResultadoMatch, extracao: ExtracaoDaVaga, perfil: Perfil, area: str
) -> bool:
    if AVISO_FORA_DAS_AREAS_DE_INTERESSE in resultado.avisos_objetivos:
        return tem_subarea_da_area(extracao, area)
    return not subareas_reconhecidas(extracao) and pertence_a_formacao(extracao, perfil, area)


def aviso_da_reserva(extracao: ExtracaoDaVaga) -> str:
    return AVISO_DA_RESERVA if subareas_reconhecidas(extracao) else AVISO_DA_RESERVA_SEM_AREA


def subareas_reconhecidas(extracao: ExtracaoDaVaga) -> set[str]:
    return {
        AREA_DA_SUBAREA[normalizada]
        for subarea in extracao.areas_da_vaga
        if (normalizada := subarea.strip().casefold()) in AREA_DA_SUBAREA
    }


def tem_subarea_da_area(extracao: ExtracaoDaVaga, area: str) -> bool:
    return area in subareas_reconhecidas(extracao)


def pertence_a_formacao(extracao: ExtracaoDaVaga, perfil: Perfil, area: str) -> bool:
    if extracao.area_da_vaga == area:
        return True
    return (
        not aceita_qualquer_curso(extracao)
        and nivel_do_curso(extracao, perfil) is NivelCompatibilidade.COMPATIVEL
    )
