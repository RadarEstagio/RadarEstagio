import pytest

from radar.domain.areas import (
    COMPUTACAO,
    area_do_curso,
    curso_de_nivel_tecnico,
    descricao_e_da_area,
    formacao_de_nivel_superior,
    normalizar_curso,
    semestres_do_curso,
    termos_de_busca,
    titulo_e_da_area,
    titulo_e_de_outra_area,
)


@pytest.mark.parametrize(
    ("curso", "esperada"),
    [
        ("Engenharia de Software", COMPUTACAO),
        ("Ciência da Computação", COMPUTACAO),
        ("Análise e Desenvolvimento de Sistemas", COMPUTACAO),
        ("Gestão da Tecnologia da Informação", COMPUTACAO),
        ("Direito", "direito"),
        ("Administração", "administracao"),
        ("Ciências Contábeis", "financas"),
        ("Economia", "financas"),
        ("Publicidade e Propaganda", "marketing"),
        ("Psicologia", "pessoas"),
        ("Gestão de Pessoas", "pessoas"),
        ("Comércio Exterior", "comercial"),
        ("Logística", "logistica"),
        ("Engenharia Civil", "engenharias"),
        ("Enfermagem", "saude"),
        ("Pedagogia", "educacao"),
        ("Gastronomia", "turismo"),
    ],
)
def test_reconhece_a_area_do_curso(curso: str, esperada: str):
    assert area_do_curso(curso) == esperada


@pytest.mark.parametrize("curso", ["", "   ", "Curso Que Ninguém Tem"])
def test_curso_desconhecido_nao_tem_area(curso: str):
    assert area_do_curso(curso) is None


def test_curso_com_nome_mais_especifico_vence_o_mais_generico():
    assert area_do_curso("Gestão de Pessoas") == "pessoas"
    assert area_do_curso("Gestão") == "administracao"


@pytest.mark.parametrize(
    ("titulo", "area"),
    [
        ("estagio em desenvolvimento", COMPUTACAO),
        ("estagiario de direito", "direito"),
        ("estagiario de marketing", "marketing"),
        ("estagio - controladoria", "financas"),
        ("estagiario de engenharia civil", "engenharias"),
    ],
)
def test_reconhece_o_titulo_da_propria_area(titulo: str, area: str):
    assert titulo_e_da_area(titulo, area)


def test_titulo_generico_nao_pertence_a_area_alguma():
    assert not titulo_e_da_area("estagiario", COMPUTACAO)
    assert not titulo_e_de_outra_area("estagiario", COMPUTACAO)


@pytest.mark.parametrize(
    "titulo",
    [
        "estagiario de direito",
        "estagiario de contabilidade",
        "estagiario de marketing",
        "estagiario de recursos humanos",
        "estagio em logistica",
        "estagiario de enfermagem",
    ],
)
def test_titulo_de_outra_area_e_rejeitado_para_quem_e_de_computacao(titulo: str):
    assert titulo_e_de_outra_area(titulo, COMPUTACAO)


@pytest.mark.parametrize(
    "titulo",
    ["estagio em desenvolvimento de software", "estagiario programador", "estagio em ti"],
)
def test_titulo_de_computacao_e_rejeitado_para_quem_e_de_direito(titulo: str):
    assert titulo_e_de_outra_area(titulo, "direito")


def test_a_propria_area_nunca_conta_como_outra():
    assert not titulo_e_de_outra_area("estagiario de direito", "direito")
    assert not titulo_e_de_outra_area("estagio em desenvolvimento", COMPUTACAO)


def test_descricao_confirma_a_area_quando_o_titulo_e_generico():
    assert descricao_e_da_area("vaga para estudantes de programacao", COMPUTACAO)
    assert descricao_e_da_area("rotina de escritorio de advocacia", "direito")
    assert not descricao_e_da_area("vaga para estudantes de programacao", "direito")


def test_termos_de_busca_saem_das_areas_pedidas():
    somente_computacao = termos_de_busca({COMPUTACAO})

    assert "software" in somente_computacao
    assert "direito" not in somente_computacao

    com_direito = termos_de_busca({COMPUTACAO, "direito"})

    assert "software" in com_direito
    assert "direito" in com_direito


def test_sem_area_alguma_nao_ha_termos():
    assert termos_de_busca(set()) == ()


@pytest.mark.parametrize(
    "titulo",
    [
        "estagio em gestao de projetos de software",
        "estagio em gestao de desenvolvimento android",
    ],
)
def test_vaga_de_software_nao_vaza_para_administracao(titulo: str):
    assert titulo_e_de_outra_area(titulo, "administracao")


def test_treinamento_e_desenvolvimento_continua_sendo_de_pessoas():
    assert not titulo_e_de_outra_area("estagio em treinamento e desenvolvimento", "pessoas")
    assert titulo_e_da_area("estagio em treinamento e desenvolvimento", "pessoas")


def test_vaga_de_base_de_dados_nao_vaza_para_financas():
    assert titulo_e_de_outra_area("estagio em base de dados", "financas")


@pytest.mark.parametrize(
    "titulo",
    ["estagio em tecnologia", "estagio - tecnologia da informacao", "estagio informatica"],
)
def test_titulo_generico_de_tecnologia_nao_entra_para_quem_e_de_outra_area(titulo: str):
    assert titulo_e_de_outra_area(titulo, "marketing")
    assert titulo_e_da_area(titulo, COMPUTACAO)


@pytest.mark.parametrize(
    ("curso", "esperada"),
    [
        ("Medicina Veterinária", None),
        ("Design de Interiores", None),
        ("Gestão Financeira", "financas"),
        ("Gestão de Recursos Humanos", "pessoas"),
        ("Bacharelado em Ciência da Computação", "computacao"),
        ("Tecnologia em Gestão Financeira", "financas"),
        ("Agronomia", None),
    ],
)
def test_nome_parcial_nao_inventa_area(curso, esperada):
    assert area_do_curso(curso) == esperada


def test_laboratorio_continua_reconhecido_como_titulo_de_saude():
    assert titulo_e_da_area("estagio em laboratorio de analises clinicas", "saude")
    assert not titulo_e_de_outra_area("estagio em laboratorio de inovacao", COMPUTACAO)


@pytest.mark.parametrize(
    ("curso", "esperada"),
    [
        ("Administração de Empresas", "administracao"),
        ("Administração Pública", "administracao"),
        ("Secretariado Executivo", "administracao"),
        ("Ciências Econômicas", "financas"),
        ("Design Gráfico", "marketing"),
        ("Relações Públicas", "marketing"),
        ("Engenharia de Controle e Automação", "engenharias"),
        ("Engenharia Mecatrônica", "engenharias"),
        ("Gestão de TI", COMPUTACAO),
        ("Fonoaudiologia", "saude"),
        ("Negócios Internacionais", "comercial"),
    ],
)
def test_nomes_comuns_de_curso_sao_reconhecidos_integralmente(curso: str, esperada: str):
    assert area_do_curso(curso) == esperada


@pytest.mark.parametrize(
    ("curso", "esperado"),
    [
        ("Cursando Engenharia Civil", "engenharia civil"),
        ("Graduação em Direito", "direito"),
        ("Superior em Administração", "administracao"),
        ("Estudante de Ciências Econômicas", "economia"),
        ("Bacharelado em Ciências Contábeis", "contabilidade"),
        ("Administração de Empresas", "administracao"),
        ("Engenharia Civil - completo", "engenharia civil"),
        ("Engenharia Civil completo", "engenharia civil"),
        ("Tecnólogo em ADS", "analise e desenvolvimento de sistemas"),
        ("Ciências Jurídicas", "direito"),
        ("Bacharelado em Ciências Jurídicas e Sociais", "direito"),
    ],
)
def test_normalizar_curso_tira_formacao_e_aplica_sinonimos(curso: str, esperado: str):
    assert normalizar_curso(curso) == esperado


@pytest.mark.parametrize(
    "curso", ["Ensino Superior", "Nível Superior", "Qualquer curso", "Áreas afins"]
)
def test_termo_generico_de_formacao_nao_e_curso(curso: str):
    assert normalizar_curso(curso) == ""
    assert area_do_curso(curso) is None


@pytest.mark.parametrize(
    ("curso", "esperada"),
    [("Cursando Direito", "direito"), ("Estudante de Ciências Econômicas", "financas")],
)
def test_area_do_curso_entende_formacao_e_sinonimo(curso: str, esperada: str):
    assert area_do_curso(curso) == esperada


@pytest.mark.parametrize(
    ("curso", "esperada"),
    [
        ("Direito - Bacharelado", "direito"),
        ("Ciência da Computação (Bacharelado)", COMPUTACAO),
        ("Curso Superior de Tecnologia em ADS", COMPUTACAO),
        ("Letras - Português/Inglês", "educacao"),
        ("Engenharia Elétrica/Eletrônica", "engenharias"),
        ("Comunicação Social - Jornalismo", "marketing"),
        ("Licenciatura em Matemática", "educacao"),
        ("Ciências Biológicas", "saude"),
        ("TI", COMPUTACAO),
        ("RH", "pessoas"),
    ],
)
def test_formas_comuns_do_nome_do_curso_sao_reconhecidas(curso: str, esperada: str):
    assert area_do_curso(curso) == esperada


@pytest.mark.parametrize(
    ("curso", "esperado", "area"),
    [
        ("Ciência da Computação.", "ciencia da computacao", COMPUTACAO),
        ("Direito, UERJ", "direito", "direito"),
        ("Letras, 5º período", "letras", "educacao"),
        ("Psicologia (UFRJ) - noturno", "psicologia", "pessoas"),
        ("Administração (noturno).", "administracao", "administracao"),
        ('"Pedagogia".', "pedagogia", "educacao"),
        ("- Enfermagem", "enfermagem", "saude"),
        ("T.I.", "tecnologia da informacao", COMPUTACAO),
        ("Eng. de Software", "engenharia de software", COMPUTACAO),
        ("Eng Civil", "engenharia civil", "engenharias"),
        ("Graduação em Eng. Elétrica", "engenharia eletrica", "engenharias"),
        ("Adm. Pública", "administracao publica", "administracao"),
        ("C. Contábeis", "contabilidade", "financas"),
        ("Ciênc. Econômicas", "economia", "financas"),
        ("Ciên. da Computação", "ciencia da computacao", COMPUTACAO),
    ],
)
def test_curso_com_pontuacao_complemento_ou_abreviacao_chega_ao_nome_do_catalogo(
    curso: str, esperado: str, area: str
):
    assert normalizar_curso(curso) == esperado
    assert area_do_curso(curso) == area


@pytest.mark.parametrize(
    ("curso", "esperado"),
    [
        ("Eng.", "eng"),
        ("Engenharia, UFRJ", "engenharia"),
        ("Medicina Veterinária, UFF", "medicina veterinaria"),
        ("Cursando Eng", "eng"),
    ],
)
def test_pontuacao_e_abreviacao_nao_inventam_curso(curso: str, esperado: str):
    assert normalizar_curso(curso) == esperado
    assert area_do_curso(curso) is None


def test_toda_area_sugere_habilidades_proprias_e_computacao_mantem_as_de_sempre():
    from radar.domain.areas import AREAS, AREAS_POR_NOME, HABILIDADES_GERAIS, catalogo_do_site

    assert all(len(area.habilidades) >= 8 for area in AREAS)
    assert all(len(set(area.habilidades)) == len(area.habilidades) for area in AREAS)
    assert AREAS_POR_NOME[COMPUTACAO].habilidades == (
        "Python",
        "JavaScript",
        "Java",
        "React",
        "SQL",
        "Git",
        "Excel",
        "Power BI",
        "Linux",
        "Redes",
    )
    assert "Redação" in AREAS_POR_NOME["direito"].habilidades
    assert HABILIDADES_GERAIS and catalogo_do_site()["habilidades_gerais"] == list(
        HABILIDADES_GERAIS
    )


@pytest.mark.parametrize(
    ("curso", "esperada"),
    [
        ("Tecnologia da Informação", "computacao"),
        ("Bacharelado em Tecnologia da Informação", "computacao"),
        ("Sistemas da Informação", "computacao"),
        ("Sistema da Informação", "computacao"),
        ("SI", "computacao"),
        ("Redes", "computacao"),
        ("Tecnólogo de Redes", "computacao"),
        ("Data Science", "computacao"),
        ("Técnico em T.I", "computacao"),
        ("Gestão da TI", "computacao"),
        ("Processamento de Dados", "computacao"),
        ("Tecnólogo em Gestão de RH", "pessoas"),
    ],
)
def test_nomes_de_curso_dos_anuncios_reais_sao_reconhecidos(curso: str, esperada: str):
    assert area_do_curso(curso) == esperada


def test_ensino_medio_no_titulo_nao_e_sinal_de_educacao():
    assert not titulo_e_da_area("vaga de estagio para estudantes de ensino medio", "educacao")
    assert titulo_e_da_area("estagiario pedagogia - ensino fundamental i", "educacao")
    assert titulo_e_da_area("estagio em ensino a distancia", "educacao")


@pytest.mark.parametrize(
    "curso",
    [
        "Técnico em Administração",
        "TÉCNICO EM ADMINISTRAÇÃO",
        "técnico em administração",
        "Técnica em Administração de Empresas",
        "Técnico de Informática",
        "Técnico(a) em Administração",
        "Curso Técnico em Enfermagem",
        "Cursando Técnico em Logística",
        "Ensino Técnico",
        "Ensino Médio Técnico em Logística",
        "Nível técnico",
        "Técnico em Tecnologia da Informação",
        "Alunos do curso técnico em Administração",
        "Aluna de curso técnico em Enfermagem",
        "Aluno do ensino técnico",
    ],
)
def test_reconhece_curso_de_nivel_tecnico(curso: str):
    assert curso_de_nivel_tecnico(curso)


@pytest.mark.parametrize(
    "curso",
    [
        "Tecnólogo em Análise e Desenvolvimento de Sistemas",
        "Análise e Desenvolvimento de Sistemas",
        "Tecnologia em Banco de Dados",
        "Tecnologia da Informação",
        "Gestão da Tecnologia da Informação",
        "Curso Superior de Tecnologia em Redes de Computadores",
        "CST em Gestão da TI",
        "Técnico ou Superior em Administração",
        "Técnico/Tecnólogo em Logística",
        "Curso técnico ou graduação em Enfermagem",
        "Eletrotécnica",
        "Engenharia Eletrotécnica",
        "Administração",
        "Técnico ou CST em Logística",
        "Técnico em Logística ou ADS",
    ],
)
def test_tecnologo_e_curso_superior_nao_sao_de_nivel_tecnico(curso: str):
    assert not curso_de_nivel_tecnico(curso)


@pytest.mark.parametrize(
    ("curso", "esperado"),
    [
        ("Administração", True),
        ("Tecnólogo em Computação", True),
        ("Ensino Superior", True),
        ("Nível superior completo", True),
        ("Graduação", True),
        ("Técnico em Administração", False),
        ("Ensino Técnico", False),
        ("Ensino médio", False),
        ("Áreas afins", False),
    ],
)
def test_formacao_de_nivel_superior(curso: str, esperado: bool):
    assert formacao_de_nivel_superior(curso) is esperado


@pytest.mark.parametrize(
    ("curso", "semestres"),
    [
        ("Direito", 10),
        ("Sistemas de Informação", 8),
        ("Bacharelado em Administração", 8),
        ("Engenharia Civil", 10),
        ("Medicina", 12),
        ("Engenharia de Software", None),
        ("Análise e Desenvolvimento de Sistemas", None),
        ("Curso Que Ninguém Tem", None),
        ("Publicidade e Propaganda", 8),
        ("Ciências Contábeis", 8),
        ("Técnico em Enfermagem", None),
        ("Técnico em Contabilidade", None),
        ("Tecnólogo em Administração", None),
        ("Tecnologia em Sistemas de Informação", None),
        ("Curso Superior de Tecnologia em Gestão Financeira", None),
        ("CST em Gestão", None),
    ],
)
def test_duracao_do_curso_so_e_conhecida_quando_o_padrao_e_claro(curso: str, semestres: int | None):
    assert semestres_do_curso(curso) == semestres
