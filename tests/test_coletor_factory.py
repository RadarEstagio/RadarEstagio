import json
import re
from datetime import UTC, datetime
from uuid import UUID

import httpx
from pytest_httpx import HTTPXMock

import radar.__main__ as cli
from radar.collectors.adzuna import FRASES_DE_TRABALHO_REMOTO, CotaDaAdzuna
from radar.collectors.adzuna import URL_BUSCA as URL_ADZUNA
from radar.collectors.cota import CotaDeRequisicoes
from radar.collectors.factory import (
    alguem_aceita_trabalho_remoto,
    areas_de_interesse,
    cidades_de_interesse,
    criar_coletor,
    ha_curso_desconhecido,
    termos_de_interesse,
)
from radar.collectors.jooble import URL_BUSCA as URL_JOOBLE
from radar.domain.models import Modalidade, Perfil, Usuario
from radar.settings import Settings

AGORA = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)


def usuario(
    numero: int, cidade: str, modalidade: Modalidade, curso: str = "Ciência da Computação"
) -> Usuario:
    perfil = Perfil(
        curso=curso,
        periodo=3,
        habilidades=["Python"],
        cidade=cidade,
        modalidade=modalidade,
    )
    return Usuario(id=UUID(int=numero), perfil=perfil, chat_id=str(numero))


def settings_de_teste(fontes: str) -> Settings:
    return Settings(
        _env_file=None,
        adzuna_app_id="adzuna-id",
        adzuna_app_key="adzuna-chave",
        gemini_api_key="gemini-chave",
        telegram_bot_token="telegram-token",
        telegram_chat_id="123",
        fontes=fontes,
    )


def hosts_consultados(httpx_mock: HTTPXMock) -> set[str]:
    return {requisicao.url.host for requisicao in httpx_mock.get_requests()}


def test_consulta_somente_as_fontes_selecionadas(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url=re.compile(re.escape(URL_ADZUNA)), json={"results": []})
    with httpx.Client() as cliente_http:
        criar_coletor(settings_de_teste("adzuna"), cliente_http, AGORA).coletar()

    assert hosts_consultados(httpx_mock) == {httpx.URL(URL_ADZUNA).host}


def test_jooble_selecionado_consulta_o_endpoint_do_jooble(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_JOOBLE)), json={"jobs": []}, is_reusable=True
    )
    settings = settings_de_teste("adzuna").model_copy(
        update={"fontes": "jooble", "jooble_api_key": "chave-jooble"}
    )
    with httpx.Client() as cliente_http:
        criar_coletor(settings, cliente_http, AGORA).coletar()

    assert hosts_consultados(httpx_mock) == {httpx.URL(URL_JOOBLE).host}


def settings_com_a_adzuna_e_a_jooble() -> Settings:
    return settings_de_teste("adzuna").model_copy(
        update={"fontes": "adzuna, jooble", "jooble_api_key": "chave-jooble"}
    )


def test_consulta_as_duas_fontes_quando_as_duas_estao_selecionadas(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url=re.compile(re.escape(URL_ADZUNA)), json={"results": []})
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_JOOBLE)), json={"jobs": []}, is_reusable=True
    )
    with httpx.Client() as cliente_http:
        criar_coletor(settings_com_a_adzuna_e_a_jooble(), cliente_http, AGORA).coletar()

    assert hosts_consultados(httpx_mock) == {
        httpx.URL(URL_ADZUNA).host,
        httpx.URL(URL_JOOBLE).host,
    }


def test_repassa_cidades_para_todas_as_fontes(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_ADZUNA)), json={"results": []}, is_reusable=True
    )
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_JOOBLE)), json={"jobs": []}, is_reusable=True
    )
    with httpx.Client() as cliente_http:
        criar_coletor(
            settings_com_a_adzuna_e_a_jooble(), cliente_http, AGORA, ["Niterói"]
        ).coletar()

    pedidos_a_adzuna = httpx_mock.get_requests(url=re.compile(re.escape(URL_ADZUNA)))
    pedidos_a_jooble = httpx_mock.get_requests(url=re.compile(re.escape(URL_JOOBLE)))

    assert [pedido.url.params.get("where") for pedido in pedidos_a_adzuna] == ["Niterói", None]
    assert [json.loads(pedido.content)["location"] for pedido in pedidos_a_jooble] == [
        "Niterói",
        "",
    ]


def test_cidades_de_interesse_vem_de_perfis_que_aceitam_presenca_sem_repetir():
    usuarios = [
        usuario(1, "Rio de Janeiro, RJ", Modalidade.PRESENCIAL),
        usuario(2, "rio de janeiro, RJ", Modalidade.HIBRIDO),
        usuario(3, "Niterói, RJ", Modalidade.PRESENCIAL),
        usuario(4, "São Paulo, SP", Modalidade.REMOTO),
        usuario(5, "Curitiba, PR", Modalidade.INDIFERENTE),
    ]

    assert cidades_de_interesse(usuarios) == [
        "Curitiba",
        "Niterói",
        "Rio de Janeiro",
        "rio de janeiro",
    ]


def test_perfil_de_cidade_vizinha_tambem_busca_a_maior_cidade_da_regiao():
    usuarios = [
        usuario(1, "Niterói, RJ", Modalidade.PRESENCIAL),
        usuario(2, "São Gonçalo, RJ", Modalidade.HIBRIDO),
        usuario(3, "Maricá, RJ", Modalidade.REMOTO),
        usuario(4, "Cidade Inventada", Modalidade.PRESENCIAL),
    ]

    assert cidades_de_interesse(usuarios) == [
        "Cidade Inventada",
        "Niterói",
        "Rio de Janeiro",
        "São Gonçalo",
    ]


def test_cidades_de_interesse_sem_usuarios_e_vazia():
    assert cidades_de_interesse([]) == []


def test_areas_saem_dos_cursos_de_quem_esta_cadastrado():
    de_computacao = usuario(1, "Rio de Janeiro, RJ", Modalidade.REMOTO)
    de_direito = usuario(2, "Niterói, RJ", Modalidade.REMOTO, curso="Direito")

    assert areas_de_interesse([de_computacao]) == {"computacao"}
    assert areas_de_interesse([de_computacao, de_direito]) == {"computacao", "direito"}


def test_curso_sem_area_conhecida_nao_vira_termo_de_busca():
    exotico = usuario(1, "Rio de Janeiro, RJ", Modalidade.REMOTO, curso="Curso Inventado")

    assert areas_de_interesse([exotico]) == set()
    assert termos_de_interesse([exotico]) == ()
    assert ha_curso_desconhecido([exotico])


def test_grupo_misto_mantem_os_termos_dos_cursos_conhecidos():
    de_computacao = usuario(1, "Rio", Modalidade.REMOTO)
    exotico = usuario(2, "Rio", Modalidade.REMOTO, curso="Agronomia")

    assert "software" in termos_de_interesse([de_computacao, exotico])
    assert ha_curso_desconhecido([de_computacao, exotico])


def test_termos_de_busca_acompanham_os_cursos_cadastrados():
    de_computacao = usuario(1, "Rio de Janeiro, RJ", Modalidade.REMOTO)
    de_direito = usuario(2, "Niterói, RJ", Modalidade.REMOTO, curso="Direito")

    somente_computacao = termos_de_interesse([de_computacao])

    assert "software" in somente_computacao
    assert "direito" not in somente_computacao

    com_direito = termos_de_interesse([de_computacao, de_direito])

    assert "software" in com_direito
    assert "direito" in com_direito


def test_curso_desconhecido_soma_a_busca_geral_sem_tirar_a_dirigida(httpx_mock):
    conhecido = usuario(1, "Rio", Modalidade.REMOTO)
    desconhecido = usuario(2, "Rio", Modalidade.REMOTO, curso="Agronomia")
    grupo = [conhecido, desconhecido]
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_ADZUNA)), json={"results": []}, is_reusable=True
    )
    with httpx.Client() as cliente:
        criar_coletor(
            settings_de_teste("adzuna"),
            cliente,
            AGORA,
            termos=termos_de_interesse(grupo),
            busca_geral=ha_curso_desconhecido(grupo),
        ).coletar()
    buscas = [requisicao.url.params.get("what_or") for requisicao in httpx_mock.get_requests()]
    assert any(busca and "software" in busca for busca in buscas)
    assert any(busca is None for busca in buscas)


def test_sem_curso_desconhecido_nao_ha_busca_geral(httpx_mock):
    grupo = [usuario(1, "Rio", Modalidade.REMOTO)]
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_ADZUNA)), json={"results": []}, is_reusable=True
    )
    with httpx.Client() as cliente:
        criar_coletor(
            settings_de_teste("adzuna"),
            cliente,
            AGORA,
            termos=termos_de_interesse(grupo),
            busca_geral=ha_curso_desconhecido(grupo),
        ).coletar()
    assert all("what_or" in requisicao.url.params for requisicao in httpx_mock.get_requests())


def test_quem_nao_e_presencial_aceita_trabalho_remoto():
    assert alguem_aceita_trabalho_remoto([usuario(1, "Rio", Modalidade.INDIFERENTE)])
    assert alguem_aceita_trabalho_remoto([usuario(1, "Rio", Modalidade.HIBRIDO)])
    assert alguem_aceita_trabalho_remoto([usuario(1, "Rio", Modalidade.REMOTO)])


def test_grupo_so_de_presenciais_nao_aceita_trabalho_remoto():
    assert not alguem_aceita_trabalho_remoto([usuario(1, "Rio", Modalidade.PRESENCIAL)])
    assert not alguem_aceita_trabalho_remoto([])


def test_busca_remota_chega_so_ao_coletor_da_adzuna(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_ADZUNA)), json={"results": []}, is_reusable=True
    )
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_JOOBLE)), json={"jobs": []}, is_reusable=True
    )
    with httpx.Client() as cliente:
        criar_coletor(
            settings_com_a_adzuna_e_a_jooble(),
            cliente,
            AGORA,
            termos=("software",),
            busca_remota=True,
        ).coletar()
    frases = [
        requisicao.url.params.get("what_phrase")
        for requisicao in httpx_mock.get_requests()
        if requisicao.url.host == "api.adzuna.com"
    ]
    assert [frase for frase in frases if frase] == list(FRASES_DE_TRABALHO_REMOTO)
    jooble = [r for r in httpx_mock.get_requests() if r.url.host != "api.adzuna.com"]
    assert all("home office" not in r.content.decode() for r in jooble)


def test_jooble_busca_so_estagio_mesmo_com_termos_de_area_e_busca_geral(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_JOOBLE)), json={"jobs": []}, is_reusable=True
    )
    grupo = [
        usuario(1, "Rio", Modalidade.REMOTO),
        usuario(2, "Rio", Modalidade.REMOTO, "Agronomia"),
    ]
    settings = settings_de_teste("adzuna").model_copy(
        update={"fontes": "jooble", "jooble_api_key": "teste", "dias_recentes": 5}
    )
    with httpx.Client() as cliente:
        criar_coletor(
            settings,
            cliente,
            AGORA,
            ["Niterói"],
            termos=termos_de_interesse(grupo),
            busca_geral=ha_curso_desconhecido(grupo),
        ).coletar()

    assert [json.loads(requisicao.content) for requisicao in httpx_mock.get_requests()] == [
        {
            "keywords": "estágio",
            "location": regiao,
            "page": 1,
            "ResultOnPage": 100,
            "datecreatedfrom": "2026-08-22",
        }
        for regiao in ["Niterói", ""]
    ]


def test_cota_da_jooble_chega_ao_coletor_da_jooble_e_so_a_ele(httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_ADZUNA)), json={"results": []}, is_reusable=True
    )
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_JOOBLE)), json={"jobs": []}, is_reusable=True
    )
    settings = settings_de_teste("adzuna").model_copy(
        update={"fontes": "adzuna,jooble", "jooble_api_key": "teste"}
    )
    cota_da_adzuna = CotaDaAdzuna(esperar=lambda _: None)
    cota_da_jooble = CotaDeRequisicoes()
    with httpx.Client() as cliente:
        criar_coletor(
            settings,
            cliente,
            AGORA,
            ["Niterói"],
            cota=cota_da_adzuna,
            cota_da_jooble=cota_da_jooble,
        ).coletar()

    assert cota_da_adzuna.requisicoes == 2
    assert cota_da_jooble.requisicoes == 2


def frases_pedidas_a_adzuna(httpx_mock: HTTPXMock, usuarios: list[Usuario]) -> list[str]:
    httpx_mock.add_response(
        url=re.compile(re.escape(URL_ADZUNA)), json={"results": []}, is_reusable=True
    )
    with httpx.Client() as cliente:
        cli.montar_coletor(settings_de_teste("adzuna"), cliente, usuarios).coletar()
    return [
        requisicao.url.params["what_phrase"]
        for requisicao in httpx_mock.get_requests()
        if "what_phrase" in requisicao.url.params
    ]


def test_diario_busca_vaga_remota_quando_alguem_aceita_trabalho_remoto(httpx_mock: HTTPXMock):
    grupo = [
        usuario(1, "Rio de Janeiro, RJ", Modalidade.PRESENCIAL),
        usuario(2, "Rio de Janeiro, RJ", Modalidade.INDIFERENTE),
    ]
    assert frases_pedidas_a_adzuna(httpx_mock, grupo) == list(FRASES_DE_TRABALHO_REMOTO)


def test_diario_so_de_presenciais_nao_busca_vaga_remota(httpx_mock: HTTPXMock):
    grupo = [usuario(1, "Rio de Janeiro, RJ", Modalidade.PRESENCIAL)]
    assert frases_pedidas_a_adzuna(httpx_mock, grupo) == []
