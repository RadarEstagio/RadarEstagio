from datetime import UTC, datetime

import pytest

from radar.domain.areas import AREA_DA_SUBAREA, area_do_curso
from radar.domain.models import (
    AreaDeInteresse,
    ExtracaoDaVaga,
    Modalidade,
    Perfil,
    Vaga,
)
from radar.matching.avaliacoes import AVISO_FORA_DAS_AREAS_DE_INTERESSE, pontuar_vagas
from radar.matching.regras import aplicar_regras_objetivas
from radar.matching.reserva import (
    AVISO_DA_RESERVA,
    AVISO_DA_RESERVA_SEM_AREA,
    reserva_fora_das_areas_de_interesse,
)


def vaga(numero: int) -> Vaga:
    return Vaga(
        id_externo=str(numero),
        fonte="adzuna",
        titulo=f"Estágio {numero}",
        empresa=f"Empresa {numero}",
        localizacao="Rio de Janeiro",
        descricao="descrição",
        url=f"https://exemplo.com/vaga/{numero}",
        publicada_em=datetime(2026, 8, 25, tzinfo=UTC),
        modalidade=Modalidade.REMOTO,
        descricao_completa=True,
    )


CURSO_DE_ADMINISTRACAO = ("administracao", "Administração", "Excel")
CURSO_DE_COMPUTACAO = ("computacao", "Engenharia de Software", "Python")


def extracao(
    numero: int, areas: list[str], curso: tuple[str, str, str] = CURSO_DE_ADMINISTRACAO
) -> ExtracaoDaVaga:
    area, nome, habilidade = curso
    return ExtracaoDaVaga(
        id_vaga=vaga(numero).identidade(),
        area_da_vaga=area,
        areas_da_vaga=areas,
        cursos_aceitos=[nome],
        habilidades_obrigatorias=[habilidade],
    )


def perfil(
    interesses: list[AreaDeInteresse],
    recusadas: list[AreaDeInteresse] | None = None,
    curso: tuple[str, str, str] = CURSO_DE_ADMINISTRACAO,
) -> Perfil:
    _, nome, habilidade = curso
    return Perfil(
        curso=nome,
        periodo=1,
        habilidades=[habilidade],
        cidade="Rio de Janeiro, RJ",
        modalidade=Modalidade.REMOTO,
        areas_de_interesse=interesses,
        areas_recusadas=recusadas or [],
    )


def reserva(
    areas_por_vaga: dict[int, list[str]],
    perfil_do_teste: Perfil,
    curso: tuple[str, str, str] = CURSO_DE_ADMINISTRACAO,
    alteracoes: dict[int, dict] | None = None,
):
    vagas = [vaga(numero) for numero in areas_por_vaga]
    extracoes = {
        vaga(numero).chave(): extracao(numero, areas, curso).model_copy(
            update=(alteracoes or {}).get(numero, {})
        )
        for numero, areas in areas_por_vaga.items()
    }
    novas = aplicar_regras_objetivas(
        pontuar_vagas(vagas, extracoes, perfil_do_teste), perfil_do_teste
    )
    return novas, reserva_fora_das_areas_de_interesse(
        novas, extracoes, perfil_do_teste, pontuar_vagas
    )


def test_vaga_de_outra_subarea_volta_com_a_nota_do_curso_e_o_aviso_da_reserva():
    novas, reservadas = reserva(
        {1: ["rotinas_administrativas"]}, perfil([AreaDeInteresse.GESTAO_DE_PROJETOS])
    )

    assert novas[0].nota == 35
    assert [resultado.vaga.id_externo for resultado in reservadas] == ["1"]
    assert reservadas[0].nota == 100
    assert AVISO_DA_RESERVA in reservadas[0].avisos_objetivos
    assert AVISO_FORA_DAS_AREAS_DE_INTERESSE not in reservadas[0].avisos_objetivos


def test_vaga_das_areas_marcadas_nao_entra_na_reserva():
    _, reservadas = reserva(
        {1: ["gestao_de_projetos"]}, perfil([AreaDeInteresse.GESTAO_DE_PROJETOS])
    )

    assert reservadas == []


def test_vaga_sem_subarea_da_area_do_curso_entra_com_aviso_proprio_e_sem_o_teto_de_65():
    novas, reservadas = reserva({1: []}, perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]))

    assert novas[0].nota == 65
    assert [resultado.vaga.id_externo for resultado in reservadas] == ["1"]
    assert reservadas[0].nota == 100
    assert reservadas[0].avisos_objetivos[0] == AVISO_DA_RESERVA_SEM_AREA
    assert AVISO_DA_RESERVA not in reservadas[0].avisos_objetivos


def test_vaga_da_area_do_curso_sem_subarea_e_sem_lista_de_cursos_entra_na_reserva():
    _, reservadas = reserva(
        {1: []},
        perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]),
        alteracoes={1: {"cursos_aceitos": []}},
    )

    assert [resultado.vaga.id_externo for resultado in reservadas] == ["1"]


def test_programa_sem_area_que_lista_o_curso_entra_na_reserva():
    programa = {"area_da_vaga": None, "cursos_aceitos": ["Direito", "Administração", "Engenharia"]}

    _, reservadas = reserva(
        {1: []}, perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]), alteracoes={1: programa}
    )

    assert [resultado.vaga.id_externo for resultado in reservadas] == ["1"]


@pytest.mark.parametrize(
    "sem_vinculo_com_o_curso",
    [
        {"area_da_vaga": None, "cursos_aceitos": []},
        {"area_da_vaga": None, "cursos_aceitos": [], "aceita_qualquer_curso": True},
        {"area_da_vaga": None, "cursos_aceitos": ["Qualquer curso"]},
        {"area_da_vaga": "marketing", "cursos_aceitos": ["Publicidade"]},
        {"area_da_vaga": None, "cursos_aceitos": ["Direito"]},
    ],
)
def test_vaga_sem_area_e_sem_o_curso_listado_nao_entra_na_reserva(sem_vinculo_com_o_curso):
    _, reservadas = reserva(
        {1: []},
        perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]),
        alteracoes={1: sem_vinculo_com_o_curso},
    )

    assert reservadas == []


def test_computacao_tambem_nao_tem_reserva_de_vaga_sem_area():
    _, reservadas = reserva(
        {1: []}, perfil([AreaDeInteresse.DADOS_IA], curso=CURSO_DE_COMPUTACAO), CURSO_DE_COMPUTACAO
    )

    assert reservadas == []


def test_area_recusada_nao_volta_pela_reserva():
    _, reservadas = reserva(
        {1: ["rotinas_administrativas"]},
        perfil(
            [AreaDeInteresse.GESTAO_DE_PROJETOS],
            recusadas=[AreaDeInteresse.ROTINAS_ADMINISTRATIVAS],
        ),
    )

    assert reservadas == []


def test_perfil_sem_areas_marcadas_nao_tem_reserva():
    _, reservadas = reserva({1: ["rotinas_administrativas"]}, perfil([]))

    assert reservadas == []


def test_reserva_mantem_os_limites_objetivos_da_vaga():
    presencial = perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]).model_copy(
        update={"modalidade": Modalidade.PRESENCIAL}
    )

    _, reservadas = reserva({1: ["rotinas_administrativas"]}, presencial)

    assert reservadas[0].nota == 30


@pytest.mark.parametrize("areas", [["rotinas_administrativas"], []])
def test_reserva_mantem_o_teto_de_quem_nao_mora_na_cidade_exigida(areas):
    _, reservadas = reserva(
        {1: areas},
        perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]),
        alteracoes={1: {"residencia_exigida": ["Queimados, RJ"]}},
    )

    assert reservadas[0].nota == 35
    assert "Exige morar em Queimados, RJ" in reservadas[0].avisos_objetivos


def test_computacao_nao_tem_reserva_porque_outra_subarea_e_outra_profissao():
    novas, reservadas = reserva(
        {1: ["suporte_tecnico"]},
        perfil([AreaDeInteresse.DADOS_IA], curso=CURSO_DE_COMPUTACAO),
        CURSO_DE_COMPUTACAO,
    )

    assert novas[0].nota == 35
    assert reservadas == []


def test_curso_fora_do_catalogo_nao_tem_reserva():
    sem_area = perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]).model_copy(
        update={"curso": "Curso Que Ninguém Conhece"}
    )

    _, reservadas = reserva({1: ["rotinas_administrativas"]}, sem_area)

    assert reservadas == []


def test_vaga_de_outro_campo_nao_entra_na_reserva():
    _, reservadas = reserva({1: ["suporte_tecnico"]}, perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]))

    assert reservadas == []


def test_vaga_de_outro_campo_nao_entra_mesmo_com_todas_as_subareas_do_curso_marcadas():
    todas = [
        area
        for area in AreaDeInteresse
        if AREA_DA_SUBAREA[area.value] == area_do_curso("Administração")
    ]

    _, reservadas = reserva({1: ["vendas"], 2: ["suporte_tecnico"]}, perfil(todas))

    assert reservadas == []


def test_vaga_com_uma_subarea_do_curso_entre_outras_entra_na_reserva():
    _, reservadas = reserva(
        {1: ["suporte_tecnico", "rotinas_administrativas"]},
        perfil([AreaDeInteresse.GESTAO_DE_PROJETOS]),
    )

    assert [resultado.vaga.id_externo for resultado in reservadas] == ["1"]
