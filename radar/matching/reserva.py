from collections.abc import Callable

from radar.domain.areas import AREA_DA_SUBAREA, COMPUTACAO, area_do_curso
from radar.domain.models import ChaveDaVaga, ExtracaoDaVaga, Perfil, ResultadoMatch, Vaga
from radar.matching.avaliacoes import AVISO_FORA_DAS_AREAS_DE_INTERESSE
from radar.matching.regras import aplicar_regras_objetivas

QUANTIDADE_DA_RESERVA = 3
AREAS_SEM_RESERVA = frozenset({COMPUTACAO})
AVISO_DA_RESERVA = (
    "Fora das áreas que você marcou: veio porque hoje nenhuma vaga delas passou na nota mínima"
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
        if AVISO_FORA_DAS_AREAS_DE_INTERESSE in resultado.avisos_objetivos
        and tem_subarea_da_area(extracoes[resultado.vaga.chave()], area)
    ]
    if not fora:
        return []
    sem_areas = perfil.model_copy(update={"areas_de_interesse": []})
    reavaliadas = aplicar_regras_objetivas(pontuador(fora, extracoes, sem_areas), sem_areas)
    return [
        resultado.model_copy(
            update={"avisos_objetivos": [AVISO_DA_RESERVA, *resultado.avisos_objetivos]}
        )
        for resultado in reavaliadas
    ]


def tem_subarea_da_area(extracao: ExtracaoDaVaga, area: str) -> bool:
    return any(
        AREA_DA_SUBAREA.get(subarea.strip().casefold()) == area
        for subarea in extracao.areas_da_vaga
    )
