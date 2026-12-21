from datetime import UTC, datetime

import pytest

from radar.domain.models import Modalidade, Vaga
from radar.filtering.duplicatas import (
    chave_de_duplicata,
    descricoes_semelhantes,
    mais_completa,
    remover_duplicatas,
    remover_republicacoes_de,
    republicacao_da_mesma_empresa,
)


def vaga(
    titulo: str = "Estágio em Desenvolvimento",
    empresa: str = "Empresa Exemplo",
    fonte: str = "adzuna",
    descricao: str = "descrição",
    modalidade: Modalidade | None = None,
    numero: int = 1,
    localizacao: str = "Rio de Janeiro",
) -> Vaga:
    return Vaga(
        id_externo=str(numero),
        fonte=fonte,
        titulo=titulo,
        empresa=empresa,
        localizacao=localizacao,
        descricao=descricao,
        url=f"https://{fonte}.com/vaga/{numero}",
        publicada_em=datetime(2026, 8, 25, tzinfo=UTC),
        modalidade=modalidade,
    )


def test_chave_ignora_acentos_maiusculas_pontuacao_e_espacos_extras():
    assert chave_de_duplicata(vaga("Estágio - Desenvolvimento  ", "Empresa Exemplo ")) == (
        chave_de_duplicata(vaga("ESTAGIO DESENVOLVIMENTO", "empresa exemplo"))
    )


def test_chave_distingue_empresas_diferentes_com_o_mesmo_titulo():
    assert chave_de_duplicata(vaga(empresa="A")) != chave_de_duplicata(vaga(empresa="B"))


def test_mais_completa_prefere_quem_informa_modalidade():
    sem = vaga(descricao="descrição bem mais longa que a outra")
    com = vaga(fonte="gupy", descricao="curta", modalidade=Modalidade.REMOTO)

    assert mais_completa(sem, com) is com
    assert mais_completa(com, sem) is com


def test_mais_completa_desempata_pela_descricao_mais_longa():
    curta = vaga(descricao="curta")
    longa = vaga(fonte="gupy", descricao="descrição mais longa", numero=2)

    assert mais_completa(curta, longa) is longa
    assert mais_completa(longa, curta) is longa


TRECHO_DA_JOOBLE = "...apoiar o time de desenvolvimento web nas rotinas do produto " * 5


def trecho_da_jooble(descricao: str = TRECHO_DA_JOOBLE, numero: int = 9) -> Vaga:
    return vaga(fonte="jooble", descricao=descricao, numero=numero).model_copy(
        update={"descricao_completa": False}
    )


def test_mais_completa_prefere_a_copia_curta_e_completa_da_adzuna_ao_trecho_mais_longo_da_jooble():
    da_adzuna = vaga(descricao="Estágio em desenvolvimento web com Python e Django.")
    da_jooble = trecho_da_jooble()

    assert len(da_jooble.descricao) > len(da_adzuna.descricao)
    assert mais_completa(da_adzuna, da_jooble) is da_adzuna
    assert mais_completa(da_jooble, da_adzuna) is da_adzuna


def test_mais_completa_prefere_a_copia_cortada_da_adzuna_ao_trecho_da_jooble():
    cortada = vaga(descricao="Estágio em desenvolvimento web. " * 4).model_copy(
        update={"descricao_completa": False}
    )
    da_jooble = trecho_da_jooble()

    assert len(da_jooble.descricao) > len(cortada.descricao)
    assert mais_completa(cortada, da_jooble) is cortada
    assert mais_completa(da_jooble, cortada) is cortada


def test_mais_completa_entre_dois_trechos_da_jooble_segue_pela_descricao_mais_longa():
    curto = trecho_da_jooble("...apoiar o time de desenvolvimento web...", numero=8)
    longo = trecho_da_jooble()

    assert mais_completa(curto, longo) is longo
    assert mais_completa(longo, curto) is longo


def test_mais_completa_entre_duas_copias_da_adzuna_segue_preferindo_a_cortada_mais_longa():
    curta_e_completa = vaga(descricao="Estágio em desenvolvimento web com Python e Django.")
    cortada_em_500 = vaga(descricao="x" * 500, numero=2).model_copy(
        update={"descricao_completa": False}
    )

    assert mais_completa(curta_e_completa, cortada_em_500) is cortada_em_500
    assert mais_completa(cortada_em_500, curta_e_completa) is cortada_em_500


def test_mais_completa_olha_a_modalidade_antes_de_olhar_a_fonte_que_so_entrega_trecho():
    da_adzuna = vaga(descricao="Estágio em desenvolvimento web com Python e Django.")
    da_jooble_com_modalidade = trecho_da_jooble().model_copy(
        update={"modalidade": Modalidade.REMOTO}
    )

    assert mais_completa(da_adzuna, da_jooble_com_modalidade) is da_jooble_com_modalidade
    assert mais_completa(da_jooble_com_modalidade, da_adzuna) is da_jooble_com_modalidade


def test_remover_duplicatas_fica_com_a_copia_da_adzuna_quando_a_jooble_traz_o_mesmo_anuncio():
    da_adzuna = vaga(descricao="Estágio em desenvolvimento web com Python e Django.")
    da_jooble = trecho_da_jooble()

    assert remover_duplicatas([da_adzuna, da_jooble]) == [da_adzuna]
    assert remover_duplicatas([da_jooble, da_adzuna]) == [da_adzuna]


def test_mais_completa_em_empate_total_mantem_a_primeira():
    primeira = vaga(numero=1)
    segunda = vaga(numero=2)

    assert mais_completa(primeira, segunda) is primeira


def test_remover_duplicatas_mantem_a_versao_mais_completa_na_posicao_original():
    adzuna = vaga(fonte="adzuna", numero=1)
    outra = vaga(titulo="Estágio em Dados", numero=2)
    gupy = vaga(fonte="gupy", modalidade=Modalidade.HIBRIDO, numero=3)

    resultado = remover_duplicatas([adzuna, outra, gupy])

    assert resultado == [gupy, outra]


def test_remover_duplicatas_preserva_lista_sem_repeticao():
    vagas = [vaga(numero=1), vaga(titulo="Estágio em Dados", numero=2)]

    assert remover_duplicatas(vagas) == vagas
    assert remover_duplicatas([]) == []


ANUNCIO = (
    "Dar apoio e suporte nas atividades de desenvolvimento das ferramentas no site. "
    "Requisitos: desejável conhecimento em PHP orientado a objeto, MySQL, SQL, HTML5, "
    "JavaScript e REST API. Necessário cursando graduação em Ciência da Computação."
)
ANUNCIO_COM_SALARIO = ANUNCIO.replace("Requisitos:", "1000,00")


def test_descricoes_quase_iguais_sao_semelhantes():
    assert descricoes_semelhantes(vaga(descricao=ANUNCIO), vaga(descricao=ANUNCIO_COM_SALARIO))


def test_descricoes_diferentes_nao_sao_semelhantes():
    outra = "Estágio em suporte de infraestrutura, redes e atendimento a usuários internos."
    assert not descricoes_semelhantes(vaga(descricao=ANUNCIO), vaga(descricao=outra))


def test_descricao_curta_nunca_e_semelhante():
    curta = "Vaga de estágio em TI. Envie seu currículo."
    assert not descricoes_semelhantes(vaga(descricao=""), vaga(descricao=""))
    assert not descricoes_semelhantes(vaga(descricao=curta), vaga(descricao=curta))


def test_remover_duplicatas_une_o_mesmo_anuncio_republicado_por_agregadores():
    original = vaga("Estágio em Programação", "BuscarVagas", descricao=ANUNCIO, numero=1)
    republicada = vaga("Estágio em Programação", "Divulga Vagas", descricao=ANUNCIO, numero=2)
    com_salario = vaga(
        "Estágio em Programação",
        "Divulga Vagas - Consultoria",
        descricao=ANUNCIO_COM_SALARIO,
        numero=3,
    )

    assert remover_duplicatas([original, republicada, com_salario]) == [original]


def test_remover_duplicatas_une_a_republicacao_da_jooble_na_copia_da_adzuna():
    da_adzuna = vaga("Estágio em Programação", "BuscarVagas", descricao=ANUNCIO)
    da_jooble = trecho_da_jooble(f"{ANUNCIO} Bolsa e benefícios a combinar.").model_copy(
        update={"titulo": "Estágio em Programação", "empresa": "Divulga Vagas"}
    )

    assert len(da_jooble.descricao) > len(da_adzuna.descricao)
    assert remover_duplicatas([da_adzuna, da_jooble]) == [da_adzuna]
    assert remover_duplicatas([da_jooble, da_adzuna]) == [da_adzuna]


def test_descricao_truncada_pela_fonte_com_final_diferente_ainda_e_semelhante():
    cabecalho = (
        ANUNCIO + " Desejável também noções de Git, Docker e metodologias ágeis no dia a dia."
    )
    completa = cabecalho + " Benefícios: vale transporte, refeição no local e bolsa auxílio."
    truncada = cabecalho + " Horário: segunda a sexta, das 9h às 15h, na Barra da"
    assert descricoes_semelhantes(vaga(descricao=completa), vaga(descricao=truncada))


def test_remover_duplicatas_ignora_sufixo_de_agregador_no_titulo():
    original = vaga(
        "Estagiário de TI - São Gonçalo - RJ", "BuscarVagas", descricao=ANUNCIO, numero=1
    )
    com_sufixo = vaga(
        "Estagiário de TI - São Gonçalo - RJ - Vaga", "Divulga Vagas", descricao=ANUNCIO, numero=2
    )

    assert remover_duplicatas([original, com_sufixo]) == [original]


def test_remover_duplicatas_mantem_mesmo_titulo_em_cidades_diferentes():
    rio = vaga("Estágio em Programação", "A", descricao=ANUNCIO, numero=1)
    salvador = vaga(
        "Estágio em Programação", "B", descricao=ANUNCIO, numero=2, localizacao="Salvador, Bahia"
    )

    assert remover_duplicatas([rio, salvador]) == [rio, salvador]


def test_remover_duplicatas_mantem_mesmo_titulo_com_descricoes_diferentes():
    primeira = vaga("Estágio em TI", "A", descricao=ANUNCIO, numero=1)
    segunda = vaga(
        "Estágio em TI", "B", descricao="Suporte a usuários e manutenção de redes.", numero=2
    )

    assert remover_duplicatas([primeira, segunda]) == [primeira, segunda]


def test_remover_republicacoes_de_descarta_anuncio_igual_ao_ja_conhecido():
    enviada = vaga("Estagio Programador - Rio de Janeiro - Rj", "Divulga Vagas", descricao=ANUNCIO)
    republicada = vaga(
        "Estagio Programador - Rio de Janeiro - Rj - Vaga",
        "BuscarVagas",
        descricao=ANUNCIO_COM_SALARIO,
        numero=2,
    )
    inedita = vaga("Estágio em Dados", "Outra Empresa", descricao=ANUNCIO, numero=3)

    assert remover_republicacoes_de([republicada, inedita], [enviada]) == [inedita]


def test_remover_republicacoes_de_mantem_mesmo_titulo_com_descricao_diferente():
    enviada = vaga("Estágio em TI", "A", descricao=ANUNCIO)
    outra = vaga(
        "Estágio em TI",
        "B",
        descricao="Suporte a usuários, manutenção de redes e atendimento interno na sede.",
        numero=2,
    )

    assert remover_republicacoes_de([outra], [enviada]) == [outra]


def test_remover_republicacoes_de_sem_conhecidas_mantem_tudo():
    candidatas = [vaga("Estágio em TI", "A", descricao=ANUNCIO)]

    assert remover_republicacoes_de(candidatas, []) == candidatas


TEXTO_DE_AGENCIA = (
    "Agência de integração seleciona estudantes de Administração do terceiro ao sexto período "
    "para estágio em empresa parceira no Centro do Rio de Janeiro, com bolsa auxílio, auxílio "
    "transporte, seguro de vida, recesso remunerado, carga de seis horas diárias de segunda a "
    "sexta e possibilidade de efetivação ao fim do contrato."
)


def test_republicacao_da_mesma_empresa_nao_junta_clientes_diferentes_com_texto_de_agencia():
    marcada = vaga(
        "Estágio em Administração",
        "Vistorias Rio",
        descricao=TEXTO_DE_AGENCIA + " Atividades: vistoria de imóveis e laudos.",
    )
    de_outra_empresa = vaga(
        "Estágio em Administração",
        "Engenharia Rio",
        descricao=TEXTO_DE_AGENCIA + " Atividades: apoio ao canteiro de obras.",
        numero=2,
    )

    assert remover_republicacoes_de([de_outra_empresa], [marcada]) == []
    assert remover_republicacoes_de(
        [de_outra_empresa], [marcada], republicacao_da_mesma_empresa
    ) == [de_outra_empresa]


@pytest.mark.parametrize(
    ("empresa_marcada", "empresa_republicada"),
    [
        ("Divulga Vagas", "DIVULGA VAGAS"),
        ("Empresa não informada", "BuscarVagas"),
        ("BuscarVagas", "Confidencial"),
        ("Divulga Vagas", ""),
    ],
)
def test_republicacao_da_mesma_empresa_ou_de_empresa_sem_nome_continua_junta(
    empresa_marcada: str, empresa_republicada: str
):
    marcada = vaga("Estágio em Programação", empresa_marcada, descricao=ANUNCIO)
    republicada = vaga(
        "Estágio em Programação - Vaga",
        empresa_republicada,
        descricao=ANUNCIO_COM_SALARIO,
        numero=2,
    )

    assert remover_republicacoes_de([republicada], [marcada], republicacao_da_mesma_empresa) == []


def test_republicacao_da_mesma_empresa_ainda_exige_descricao_semelhante():
    marcada = vaga("Estágio em TI", "A", descricao=ANUNCIO)
    outra = vaga("Estágio em TI", "A", descricao=OUTRO_ANUNCIO, numero=2)

    assert not republicacao_da_mesma_empresa(marcada, outra)


OUTRO_ANUNCIO = (
    "Apoio ao setor financeiro no lançamento de notas, conciliação bancária e controle de "
    "contas a pagar e a receber. Necessário cursar Administração ou Ciências Contábeis a "
    "partir do terceiro período, com disponibilidade de seis horas por dia."
)


@pytest.mark.parametrize(
    "empresa", ["Empresa não informada", "Confidencial", "EMPRESA CONFIDENCIAL", "", "  "]
)
def test_empresa_sem_nome_nao_junta_anuncios_diferentes_com_o_mesmo_titulo(empresa: str):
    primeira = vaga("Estágio Administrativo", empresa, descricao=ANUNCIO, numero=1)
    segunda = vaga("Estágio Administrativo", empresa, descricao=OUTRO_ANUNCIO, numero=2)

    assert remover_duplicatas([primeira, segunda]) == [primeira, segunda]


def test_empresa_sem_nome_ainda_une_o_mesmo_anuncio_republicado():
    original = vaga("Estágio em Programação", "Empresa não informada", descricao=ANUNCIO)
    republicada = vaga(
        "Estágio em Programação",
        "Empresa não informada",
        descricao=ANUNCIO_COM_SALARIO,
        numero=2,
    )

    assert remover_duplicatas([original, republicada]) == [original]


def test_empresa_sem_nome_ainda_une_anuncio_curto_repetido_com_o_mesmo_texto():
    curta = "Alimentação de planilhas, cadastro de imóveis e atendimento telefônico."
    original = vaga("ESTAGIO ADMINISTRATIVO", "Empresa não informada", descricao=curta)
    repetida = vaga(
        "Estágio Administrativo",
        "Empresa não informada",
        descricao=curta.upper().rstrip("."),
        numero=2,
    )

    assert remover_duplicatas([original, repetida]) == [original]


def test_linguagens_que_so_diferem_pelo_simbolo_nao_sao_duplicatas():
    csharp = vaga("Estágio em Desenvolvimento C#", numero=1)
    cpp = vaga("Estágio em Desenvolvimento C++", numero=2)
    c = vaga("Estágio em Desenvolvimento C", numero=3)

    assert remover_duplicatas([csharp, cpp, c]) == [csharp, cpp, c]


def test_republicacao_nao_junta_linguagens_que_so_diferem_pelo_simbolo():
    csharp = vaga("Estágio Desenvolvedor C#", "BuscarVagas", descricao=ANUNCIO, numero=1)
    cpp = vaga("Estágio Desenvolvedor C++", "Divulga Vagas", descricao=ANUNCIO, numero=2)

    assert remover_duplicatas([csharp, cpp]) == [csharp, cpp]
    assert remover_republicacoes_de([cpp], [csharp]) == [cpp]


def test_simbolo_de_linguagem_ainda_ignora_caixa_acento_e_pontuacao():
    original = vaga("Estágio - Desenvolvedor C#/.NET", numero=1)
    variacao = vaga("ESTAGIO DESENVOLVEDOR c# .net", numero=2)

    assert remover_duplicatas([original, variacao]) == [original]


def test_mesma_vaga_em_cidades_diferentes_nao_e_duplicata():
    em_sao_paulo = vaga(localizacao="São Paulo", numero=1)
    em_recife = vaga(localizacao="Recife", numero=2)

    restantes = remover_duplicatas([em_sao_paulo, em_recife])

    assert [vaga.localizacao for vaga in restantes] == ["São Paulo", "Recife"]


def test_cidades_de_mesmo_nome_em_estados_diferentes_nao_sao_duplicatas():
    no_piaui = vaga(localizacao="Bom Jesus, Piauí", numero=1)
    no_rio_grande_do_sul = vaga(localizacao="Bom Jesus, RS", numero=2)

    assert remover_duplicatas([no_piaui, no_rio_grande_do_sul]) == [
        no_piaui,
        no_rio_grande_do_sul,
    ]


def test_republicacao_nao_junta_cidades_de_mesmo_nome_em_estados_diferentes():
    no_piaui = vaga(
        "Estágio em Programação",
        "BuscarVagas",
        descricao=ANUNCIO,
        localizacao="Bom Jesus, Piauí",
    )
    no_rio_grande_do_sul = vaga(
        "Estágio em Programação",
        "Divulga Vagas",
        descricao=ANUNCIO_COM_SALARIO,
        numero=2,
        localizacao="Bom Jesus, Rio Grande do Sul",
    )

    assert remover_duplicatas([no_piaui, no_rio_grande_do_sul]) == [
        no_piaui,
        no_rio_grande_do_sul,
    ]
    assert remover_republicacoes_de([no_rio_grande_do_sul], [no_piaui]) == [no_rio_grande_do_sul]


@pytest.mark.parametrize(
    ("com_estado", "outra_forma"),
    [
        ("Niterói, Estado do Rio de Janeiro", "Niterói"),
        ("Rio de Janeiro, Estado do Rio de Janeiro", "Rio de Janeiro, Rio de Janeiro"),
        ("São Paulo, Estado de São Paulo", "São Paulo, SP"),
    ],
)
def test_mesma_cidade_escrita_de_outra_forma_segue_duplicata(com_estado: str, outra_forma: str):
    da_adzuna = vaga(numero=1, localizacao=com_estado)
    da_gupy = vaga(fonte="gupy", numero=2, localizacao=outra_forma, modalidade=Modalidade.HIBRIDO)
    original = vaga(
        "Estágio em Programação",
        "BuscarVagas",
        descricao=ANUNCIO,
        numero=3,
        localizacao=com_estado,
    )
    republicada = vaga(
        "Estágio em Programação",
        "Divulga Vagas",
        descricao=ANUNCIO_COM_SALARIO,
        numero=4,
        localizacao=outra_forma,
    )

    assert remover_duplicatas([da_adzuna, da_gupy]) == [da_gupy]
    assert remover_duplicatas([original, republicada]) == [original]
    assert remover_republicacoes_de([republicada], [original]) == []


def test_cidade_sem_estado_de_nome_repetido_nao_e_unida_por_palpite():
    sem_estado = vaga(localizacao="Bom Jesus", numero=1)
    no_piaui = vaga(localizacao="Bom Jesus, PI", numero=2)

    assert remover_duplicatas([sem_estado, no_piaui]) == [sem_estado, no_piaui]


def test_mesma_vaga_na_mesma_cidade_por_duas_fontes_continua_sendo_uma_so():
    da_adzuna = vaga(fonte="adzuna", numero=1, localizacao="Rio de Janeiro, RJ")
    da_gupy = vaga(
        fonte="gupy", numero=2, localizacao="Rio de Janeiro", modalidade=Modalidade.HIBRIDO
    )

    restantes = remover_duplicatas([da_adzuna, da_gupy])

    assert len(restantes) == 1
    assert restantes[0].fonte == "gupy"


TRECHO_DA_JOOBLE = (
    "...apoio às rotinas do time de dados, construção de painéis em Power BI, manutenção de "
    "bases no SQL Server, documentação de indicadores e contato com as áreas de negócio para "
    "levantar as necessidades de cada relatório semanal."
)


@pytest.mark.parametrize(
    ("titulo_enviado", "titulo_novo"),
    [
        ("Estagiário em Banco de Dados", "Estagiário em Banco de Dados - SP"),
        ("ESTAGIARIO DE TELECOM", "ESTAGIARIO DE TELECOM - RJ"),
        ("Estágio de Direito - RJ", "Estágio de Direito - RJ - RJ"),
        ("Estágio em Dados – SP", "Estágio em Dados"),
    ],
)
def test_sufixo_de_estado_no_titulo_nao_separa_a_republicacao(
    titulo_enviado: str, titulo_novo: str
):
    enviada = vaga(titulo_enviado, "Hyperativa", descricao=ANUNCIO)
    republicada = vaga(titulo_novo, "Hyperativa", descricao=ANUNCIO_COM_SALARIO, numero=2)

    assert remover_republicacoes_de([republicada], [enviada]) == []


@pytest.mark.parametrize("titulo", ["Estágio - TI", "Estágio em Dados - Remoto", "Estágio PA"])
def test_final_do_titulo_que_nao_e_estado_continua_valendo(titulo: str):
    enviada = vaga("Estágio", "Hyperativa", descricao=ANUNCIO)
    outra = vaga(titulo, "Hyperativa", descricao=ANUNCIO_COM_SALARIO, numero=2)

    assert remover_republicacoes_de([outra], [enviada]) == [outra]


@pytest.mark.parametrize(
    ("empresa_enviada", "empresa_nova"),
    [
        ("Porto", "Porto"),
        ("TransUnion LLC", "TransUnion"),
        ("Álamo Engenharia S/A", "Alamo Engenharia"),
    ],
)
def test_trecho_da_jooble_da_mesma_empresa_e_titulo_e_a_vaga_ja_enviada(
    empresa_enviada: str, empresa_nova: str
):
    enviada = vaga("Estágio em Governança de Dados", empresa_enviada, descricao=ANUNCIO)
    trecho = vaga(
        "Estágio em Governança de Dados",
        empresa_nova,
        fonte="jooble",
        descricao=TRECHO_DA_JOOBLE,
        numero=2,
    )

    assert remover_republicacoes_de([trecho], [enviada]) == []
    assert remover_republicacoes_de([enviada], [trecho]) == []


def test_trecho_da_jooble_e_a_mesma_vaga_da_adzuna_na_mesma_execucao():
    completa = vaga("Pessoa Estagiária de BI", "WPP Media", descricao=ANUNCIO)
    trecho = vaga(
        "Pessoa Estagiária de BI - SP",
        "WPP Media",
        fonte="jooble",
        descricao=TRECHO_DA_JOOBLE,
        numero=2,
    )

    assert remover_duplicatas([trecho, completa]) == [completa]


def test_trecho_da_jooble_de_outra_empresa_com_o_mesmo_titulo_continua():
    enviada = vaga("Estágio em Administração", "Vistorias Rio", descricao=ANUNCIO)
    trecho = vaga(
        "Estágio em Administração",
        "Engenharia Rio",
        fonte="jooble",
        descricao=TRECHO_DA_JOOBLE,
        numero=2,
    )

    assert remover_republicacoes_de([trecho], [enviada]) == [trecho]


def test_mesma_agencia_e_titulo_com_descricoes_completas_diferentes_continua():
    enviada = vaga("Estágio em Administração", "Fundação Mudes", descricao=ANUNCIO)
    outra = vaga("Estágio em Administração", "Fundação Mudes", descricao=OUTRO_ANUNCIO, numero=2)

    assert remover_republicacoes_de([outra], [enviada]) == [outra]


@pytest.mark.parametrize("empresa", ["Empresa não informada", "Confidencial"])
def test_empresa_sem_nome_nao_torna_o_trecho_a_mesma_vaga(empresa: str):
    enviada = vaga("Estágio em Governança de Dados", empresa, descricao=ANUNCIO)
    trecho = vaga(
        "Estágio em Governança de Dados",
        empresa,
        fonte="jooble",
        descricao=TRECHO_DA_JOOBLE,
        numero=2,
    )

    assert remover_republicacoes_de([trecho], [enviada]) == [trecho]


def test_empresa_de_uma_palavra_generica_nao_casa_com_outra_que_comeca_igual():
    enviada = vaga("Estágio em Governança de Dados", "Grupo", descricao=ANUNCIO)
    trecho = vaga(
        "Estágio em Governança de Dados",
        "Grupo Kriativa",
        fonte="jooble",
        descricao=TRECHO_DA_JOOBLE,
        numero=2,
    )

    assert remover_republicacoes_de([trecho], [enviada]) == [trecho]


def test_anuncio_curto_demais_para_comparar_da_mesma_empresa_e_titulo_e_a_mesma_vaga():
    enviada = vaga("Estágio em Administração Financeira", "Cocari", descricao=ANUNCIO)
    curta = vaga(
        "Estágio em Administração Financeira", "Cocari", descricao="Vaga de estágio.", numero=2
    )

    assert remover_republicacoes_de([curta], [enviada]) == []


@pytest.mark.parametrize(
    "sem_nome",
    [
        vaga("Estágio em TI", "Empresa não informada", descricao=ANUNCIO_COM_SALARIO + " Extra."),
        vaga(
            "Estágio em TI",
            "Confidencial",
            descricao=ANUNCIO,
            modalidade=Modalidade.REMOTO,
            numero=2,
        ),
    ],
)
def test_copia_com_empresa_identificada_vence_a_copia_sem_nome(sem_nome: Vaga):
    identificada = vaga("Estágio em TI", "Acme Tecnologia", descricao=ANUNCIO, numero=3)

    assert remover_duplicatas([sem_nome, identificada]) == [identificada]
    assert remover_duplicatas([identificada, sem_nome]) == [identificada]


@pytest.mark.parametrize(
    "titulo", ["Estágio", "Estagiário de Direito", "Estágio em Administração", "Estagiário TI"]
)
def test_titulo_generico_nao_junta_vagas_so_pela_empresa(titulo: str):
    enviada = vaga(titulo, "Banco Exemplo", descricao="Estágio na área jurídica. Cursando Direito.")
    outra = vaga(titulo, "Banco Exemplo", descricao=ANUNCIO, numero=2)

    assert remover_republicacoes_de([outra], [enviada]) == [outra]


TEXTO_INSTITUCIONAL = (
    "Quando você entra para a Caterpillar, faz parte de uma equipe global que constrói "
    "comunidades mais fortes e sustentáveis. Valorizamos diversidade, segurança, integridade, "
    "excelência, trabalho em equipe e compromisso com clientes, fornecedores e parceiros em "
    "mais de cento e noventa países."
)
CORPO_DA_VAGA_DE_ADOCAO_DIGITAL = (
    "Você vai apoiar o time de adoção digital e sucesso do cliente na implantação das "
    "ferramentas conectadas da frota, acompanhar indicadores de uso das plataformas, preparar "
    "treinamentos para revendedores, mapear dúvidas recorrentes dos usuários, consolidar "
    "relatórios mensais em Power BI e propor melhorias na jornada dos clientes. Requisitos: "
    "cursar Engenharia, Administração ou Sistemas de Informação com formatura prevista entre "
    "dezembro de 2027 e julho de 2028, inglês avançado, Excel intermediário e boa comunicação. "
    "Benefícios: bolsa auxílio, refeitório, transporte fretado, assistência médica e odontológica."
)
CORPO_DA_VAGA_DE_CONTROLADORIA = (
    "Atuará na controladoria da fábrica com fechamento contábil, análise de custos de "
    "produção, conciliações de estoque, apuração de impostos indiretos, suporte às auditorias "
    "externas e elaboração do orçamento anual junto aos gestores das linhas de montagem. "
    "Desejável conhecimento de SAP, Excel avançado e espanhol. Cursando Ciências Contábeis ou "
    "Economia a partir do quarto semestre, com disponibilidade de trinta horas semanais."
)
PREFIXO_DA_ADZUNA = "Sao Paulo, São Paulo Full time R0000407629 **Career Area:**"


def vaga_da_caterpillar(
    descricao: str,
    titulo: str = "Estagio Universitario em CAT Digital - DACS (Digital Adoption)",
    empresa: str = "Caterpillar",
    numero: int = 1,
    localizacao: str = "São Paulo, Estado de São Paulo",
) -> Vaga:
    return vaga(titulo, empresa, descricao=descricao, numero=numero, localizacao=localizacao)


def test_copia_da_mesma_vaga_com_prefixo_na_descricao_e_a_mesma_vaga():
    sem_prefixo = vaga_da_caterpillar(
        CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL,
        titulo="Estagio Universitario em CAT Digital – DACS (Digital Adoption)",
    )
    com_prefixo = vaga_da_caterpillar(
        PREFIXO_DA_ADZUNA + " " + CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL,
        empresa="Caterpillar, Inc.",
        numero=2,
    )

    assert not descricoes_semelhantes(sem_prefixo, com_prefixo)
    assert remover_duplicatas([sem_prefixo, com_prefixo]) == [com_prefixo]
    assert remover_duplicatas([com_prefixo, sem_prefixo]) == [com_prefixo]
    assert remover_republicacoes_de([sem_prefixo], [com_prefixo]) == []
    assert remover_republicacoes_de([com_prefixo], [sem_prefixo]) == []


@pytest.mark.parametrize("empresa", ["Caterpillar, Inc.", "BuscarVagas"])
def test_mesmo_titulo_com_so_o_texto_institucional_em_comum_continua(empresa: str):
    adocao_digital = vaga_da_caterpillar(
        PREFIXO_DA_ADZUNA + " " + CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL,
        empresa=empresa,
    )
    controladoria = vaga_da_caterpillar(
        CORPO_DA_VAGA_DE_CONTROLADORIA + " " + TEXTO_INSTITUCIONAL, numero=2
    )

    assert remover_duplicatas([adocao_digital, controladoria]) == [adocao_digital, controladoria]
    assert remover_republicacoes_de([controladoria], [adocao_digital]) == [controladoria]


def test_copia_com_prefixo_em_outra_cidade_continua():
    em_sao_paulo = vaga_da_caterpillar(CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL)
    em_piracicaba = vaga_da_caterpillar(
        PREFIXO_DA_ADZUNA + " " + CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL,
        numero=2,
        localizacao="Piracicaba, Estado de São Paulo",
    )

    assert remover_duplicatas([em_sao_paulo, em_piracicaba]) == [em_sao_paulo, em_piracicaba]
    assert remover_republicacoes_de([em_piracicaba], [em_sao_paulo]) == [em_piracicaba]


@pytest.mark.parametrize(
    ("empresa", "outro_nome"), [("Caterpillar", "BuscarVagas"), ("RH10", "Rh dez")]
)
def test_copia_com_prefixo_e_outro_nome_de_empresa_e_a_mesma_vaga(empresa: str, outro_nome: str):
    sem_prefixo = vaga_da_caterpillar(
        CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL, empresa=empresa
    )
    com_prefixo = vaga_da_caterpillar(
        PREFIXO_DA_ADZUNA + " " + CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL,
        empresa=outro_nome,
        numero=2,
    )

    assert not descricoes_semelhantes(sem_prefixo, com_prefixo)
    assert remover_duplicatas([sem_prefixo, com_prefixo]) == [com_prefixo]
    assert remover_republicacoes_de([sem_prefixo], [com_prefixo]) == []
    assert remover_republicacoes_de([com_prefixo], [sem_prefixo]) == []
    assert not republicacao_da_mesma_empresa(sem_prefixo, com_prefixo)


TRECHO_DO_ANUNCIO_DE_ADOCAO_DIGITAL = (
    "...acompanhar indicadores de uso das plataformas, preparar treinamentos para "
    "revendedores, mapear dúvidas recorrentes dos usuários, consolidar relatórios mensais em "
    "Power BI e propor melhorias na jornada dos clientes. Requisitos: cursar Engenharia..."
)


def anuncio_e_trecho(
    trecho: str = TRECHO_DO_ANUNCIO_DE_ADOCAO_DIGITAL, fonte_do_trecho: str = "jooble"
) -> tuple[Vaga, Vaga]:
    titulo = "Estágio em TI - Rio de Janeiro (Híbrido)"
    anuncio = vaga(
        titulo, "Seja PASA", descricao=CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL
    )
    copia = vaga(titulo, "Saúde PASA", fonte=fonte_do_trecho, descricao=trecho, numero=2)
    return anuncio, copia


def test_trecho_da_jooble_contido_no_anuncio_com_outro_nome_de_empresa_e_a_mesma_vaga():
    anuncio, trecho = anuncio_e_trecho()

    assert not descricoes_semelhantes(anuncio, trecho)
    assert remover_duplicatas([trecho, anuncio]) == [anuncio]
    assert remover_duplicatas([anuncio, trecho]) == [anuncio]
    assert remover_republicacoes_de([trecho], [anuncio]) == []
    assert remover_republicacoes_de([anuncio], [trecho]) == []


def test_trecho_da_jooble_com_palavra_que_o_anuncio_nao_tem_continua():
    anuncio, trecho = anuncio_e_trecho(
        TRECHO_DO_ANUNCIO_DE_ADOCAO_DIGITAL.replace("revendedores", "distribuidores")
    )

    assert remover_republicacoes_de([trecho], [anuncio]) == [trecho]
    assert remover_duplicatas([trecho, anuncio]) == [trecho, anuncio]


def test_trecho_da_jooble_curto_demais_contido_no_anuncio_de_outra_empresa_continua():
    anuncio, trecho = anuncio_e_trecho(
        "...preparar treinamentos para revendedores, mapear dúvidas..."
    )

    assert remover_republicacoes_de([trecho], [anuncio]) == [trecho]


def test_trecho_contido_em_outro_trecho_da_jooble_de_outra_empresa_continua():
    _, trecho = anuncio_e_trecho()
    outro_trecho = vaga(
        trecho.titulo,
        "Seja PASA",
        fonte="jooble",
        descricao=TRECHO_DO_ANUNCIO_DE_ADOCAO_DIGITAL.replace("...", " ")
        + " Benefícios: bolsa auxílio, refeitório, transporte fretado e assistência médica...",
        numero=3,
    )

    assert remover_republicacoes_de([trecho], [outro_trecho]) == [trecho]


@pytest.mark.parametrize(
    ("titulo", "titulo_sem_letras_acentuadas"),
    [
        ("Estagio em Engenharia (Inovação & IA)", "Estagio em Engenharia (Inovao & IA)"),
        ("Estágio em Engenharia de Produção", "Estgio em Engenharia de Produo"),
    ],
)
def test_titulo_que_perdeu_as_letras_acentuadas_e_a_mesma_vaga(
    titulo: str, titulo_sem_letras_acentuadas: str
):
    completa = vaga_da_caterpillar(
        CORPO_DA_VAGA_DE_ADOCAO_DIGITAL + " " + TEXTO_INSTITUCIONAL,
        titulo=titulo,
        empresa="GE Vernova",
    )
    sem_acentos = vaga_da_caterpillar(
        "**Job Description Summary** "
        + CORPO_DA_VAGA_DE_ADOCAO_DIGITAL
        + " "
        + TEXTO_INSTITUCIONAL,
        titulo=titulo_sem_letras_acentuadas,
        empresa="GE Vernova",
        numero=2,
    )

    assert remover_duplicatas([completa, sem_acentos]) == [sem_acentos]
    assert remover_duplicatas([sem_acentos, completa]) == [sem_acentos]
    assert remover_republicacoes_de([completa], [sem_acentos]) == []
    assert remover_republicacoes_de([sem_acentos], [completa]) == []


def test_titulo_sem_letras_acentuadas_ainda_exige_a_mesma_cidade():
    em_sao_paulo = vaga_da_caterpillar(
        CORPO_DA_VAGA_DE_ADOCAO_DIGITAL, titulo="Estagio em Engenharia (Inovação & IA)"
    )
    em_piracicaba = vaga_da_caterpillar(
        CORPO_DA_VAGA_DE_ADOCAO_DIGITAL,
        titulo="Estagio em Engenharia (Inovao & IA)",
        numero=2,
        localizacao="Piracicaba, Estado de São Paulo",
    )

    assert remover_republicacoes_de([em_piracicaba], [em_sao_paulo]) == [em_piracicaba]
    assert remover_duplicatas([em_sao_paulo, em_piracicaba]) == [em_sao_paulo, em_piracicaba]
