from datetime import UTC, datetime

from radar.domain.models import (
    AreaDeInteresse,
    ExtracaoDaVaga,
    Modalidade,
    Perfil,
    Vaga,
)
from radar.matching.avaliacoes import AVISO_FORA_DAS_AREAS_DE_INTERESSE, pontuar_vagas
from radar.matching.regras import aplicar_regras_objetivas
from radar.matching.reserva import AVISO_DA_RESERVA, reserva_fora_das_areas_de_interesse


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


def extracao(numero: int, areas: list[str]) -> ExtracaoDaVaga:
    return ExtracaoDaVaga(
        id_vaga=vaga(numero).identidade(),
        area_da_vaga="computacao",
        areas_da_vaga=areas,
        cursos_aceitos=["Engenharia de Software"],
        habilidades_obrigatorias=["Python"],
    )


def perfil(
    interesses: list[AreaDeInteresse], recusadas: list[AreaDeInteresse] | None = None
) -> Perfil:
    return Perfil(
        curso="Engenharia de Software",
        periodo=4,
        habilidades=["Python"],
        cidade="Rio de Janeiro, RJ",
        modalidade=Modalidade.REMOTO,
        areas_de_interesse=interesses,
        areas_recusadas=recusadas or [],
    )


def reserva(areas_por_vaga: dict[int, list[str]], perfil_do_teste: Perfil):
    vagas = [vaga(numero) for numero in areas_por_vaga]
    extracoes = {
        vaga(numero).chave(): extracao(numero, areas) for numero, areas in areas_por_vaga.items()
    }
    novas = aplicar_regras_objetivas(
        pontuar_vagas(vagas, extracoes, perfil_do_teste), perfil_do_teste
    )
    return novas, reserva_fora_das_areas_de_interesse(
        novas, extracoes, perfil_do_teste, pontuar_vagas
    )


def test_vaga_de_outra_subarea_volta_com_a_nota_do_curso_e_o_aviso_da_reserva():
    novas, reservadas = reserva({1: ["suporte_tecnico"]}, perfil([AreaDeInteresse.DADOS_IA]))

    assert novas[0].nota == 35
    assert [resultado.vaga.id_externo for resultado in reservadas] == ["1"]
    assert reservadas[0].nota == 100
    assert AVISO_DA_RESERVA in reservadas[0].avisos_objetivos
    assert AVISO_FORA_DAS_AREAS_DE_INTERESSE not in reservadas[0].avisos_objetivos


def test_vaga_das_areas_marcadas_e_vaga_sem_area_reconhecida_nao_entram_na_reserva():
    _, reservadas = reserva({1: ["dados_ia"], 2: []}, perfil([AreaDeInteresse.DADOS_IA]))

    assert reservadas == []


def test_area_recusada_nao_volta_pela_reserva():
    _, reservadas = reserva(
        {1: ["suporte_tecnico"]},
        perfil([AreaDeInteresse.DADOS_IA], recusadas=[AreaDeInteresse.SUPORTE_TECNICO]),
    )

    assert reservadas == []


def test_perfil_sem_areas_marcadas_nao_tem_reserva():
    _, reservadas = reserva({1: ["suporte_tecnico"]}, perfil([]))

    assert reservadas == []


def test_reserva_mantem_os_limites_objetivos_da_vaga():
    presencial = perfil([AreaDeInteresse.DADOS_IA]).model_copy(
        update={"modalidade": Modalidade.PRESENCIAL}
    )

    _, reservadas = reserva({1: ["suporte_tecnico"]}, presencial)

    assert reservadas[0].nota == 30
