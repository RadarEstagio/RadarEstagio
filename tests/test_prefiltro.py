from datetime import UTC, datetime

import pytest

from radar.domain.areas import titulo_e_de_outra_area
from radar.domain.models import Modalidade, Perfil, Vaga
from radar.filtering.prefiltro import (
    anuncio_sem_descricao,
    deve_descartar,
    exige_anos_de_experiencia,
    exige_ensino_medio,
    exige_ensino_tecnico,
    exige_pos_graduacao,
    exige_senioridade,
    filtrar,
    fora_da_area_do_curso,
    localizacao_incompativel,
    menciona_o_curso,
    modalidade_incompativel,
    motivo_do_descarte,
    nao_e_estagio,
    normalizar,
)

BENEFICIOS = "Bolsa auxílio, vale transporte e seguro de vida durante todo o estágio."


def vaga(
    titulo: str = "Estágio em Desenvolvimento",
    descricao: str = (
        "Vaga de estágio para estudantes de tecnologia, com bolsa auxílio, vale transporte, "
        "vale refeição e seguro de vida."
    ),
    localizacao: str = "Rio de Janeiro, Rio de Janeiro",
    modalidade: Modalidade | None = None,
    empresa: str = "Empresa Exemplo",
) -> Vaga:
    return Vaga(
        id_externo="1",
        fonte="adzuna",
        titulo=titulo,
        empresa=empresa,
        localizacao=localizacao,
        descricao=descricao,
        url="https://exemplo.com/vaga/1",
        publicada_em=datetime(2026, 8, 25, tzinfo=UTC),
        modalidade=modalidade,
    )


def perfil(
    modalidade: Modalidade = Modalidade.REMOTO,
    cidade: str = "Rio de Janeiro, RJ",
    curso: str = "Engenharia de Software",
) -> Perfil:
    return Perfil(
        curso=curso,
        periodo=4,
        habilidades=["Python"],
        cidade=cidade,
        modalidade=modalidade,
    )


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio em TI",
        "ESTAGIO - CURSO TECNOLOGIA",
        "Estagiário de TI",
        "Estagiária de Dados",
        "Software Engineering Intern",
        "Internship - Data Science",
    ],
)
def test_reconhece_estagio_no_titulo_com_e_sem_acento(titulo: str):
    assert not nao_e_estagio(vaga(titulo=titulo))


@pytest.mark.parametrize(
    "titulo",
    [
        "Analista Suporte Técnico",
        "Preceptor - Fisioterapia - Estácio Angra Dos Reis",
        "Analista de Internet",
        "International Sales Analyst",
    ],
)
def test_descarta_titulo_que_nao_e_estagio(titulo: str):
    assert nao_e_estagio(vaga(titulo=titulo))


@pytest.mark.parametrize(
    "titulo",
    [
        "Desenvolvedor Pleno",
        "Analista Sênior",
        "Analista Senior",
        "Especialista em Dados",
        "Coordenador de TI",
        "Estagiário Pleno",
    ],
)
def test_descarta_senioridade_no_titulo(titulo: str):
    assert exige_senioridade(vaga(titulo=titulo))


def test_senioridade_apenas_na_descricao_nao_descarta():
    descricao = "O estagiário reportará ao coordenador de TI e apoiará os especialistas."
    assert not exige_senioridade(vaga(descricao=descricao))


@pytest.mark.parametrize(
    "descricao",
    [
        "Requisito: 2 anos de experiência com Python.",
        "Não usamos Java. Exigimos 2 anos de experiência com Python.",
        "Experiência mínima de 3 anos.",
        "5+ anos de experiencia em suporte técnico",
        "Experiência de 2 anos em redes",
    ],
)
def test_descarta_exigencia_de_dois_ou_mais_anos_de_experiencia(descricao: str):
    assert exige_anos_de_experiencia(vaga(descricao=descricao))


@pytest.mark.parametrize(
    "descricao",
    [
        "Não exige experiência.",
        "1 ano de experiência é desejável.",
        "Empresa com 20 anos de experiência no mercado.",
        "Não exigimos 2 anos de experiência. Buscamos iniciantes.",
        "Não é necessário ter 3 anos de experiência prévia.",
        "Dispensamos 2 anos de experiência para esta vaga.",
        "Experiência com Python é um diferencial.",
    ],
)
def test_mantem_vaga_sem_exigencia_de_experiencia(descricao: str):
    assert not exige_anos_de_experiencia(vaga(descricao=descricao))


@pytest.mark.parametrize(
    "descricao",
    [
        "Duração: 2 anos. Experiência não necessária.",
        "Duração: 2 anos\nExperiência não necessária.",
        "Duração do contrato: 2 anos Experiência: não é necessária.",
        "Duração do estágio: até 2 anos\nExperiência com Excel é um diferencial.",
    ],
)
def test_duracao_do_estagio_seguida_do_rotulo_de_experiencia_nao_e_exigencia(descricao: str):
    assert not exige_anos_de_experiencia(vaga(descricao=descricao))


@pytest.mark.parametrize(
    "descricao",
    [
        "Experiência de 2 anos não é necessária.",
        "2 anos de experiência não são exigidos.",
        "Experiência mínima de 3 anos: não exigida para estudantes.",
        "2 anos de experiência prévia não é necessária.",
        "2 anos de experiência (não exigida).",
    ],
)
def test_negacao_logo_depois_da_exigencia_de_experiencia_mantem_a_vaga(descricao: str):
    assert not exige_anos_de_experiencia(vaga(descricao=descricao))


@pytest.mark.parametrize(
    "descricao",
    [
        "Duração: 6 meses. Requisito: 2 anos de experiência com Python.",
        "Requisito: 2 anos de experiência com Python. Não é necessário inglês.",
        "Experiência mínima de 3 anos em vendas e bons conhecimentos. Não exigimos inglês.",
        "Experiência de 2 anos em atendimento ao cliente, não sendo necessário inglês.",
        "Experiência de 3 anos, não precisa ter carro.",
        "2 anos de experiência com vendas; não exigimos inglês.",
        "Duração: 2 anos. Exigimos 3 anos de experiência na área.",
    ],
)
def test_exigencia_de_experiencia_com_negacao_distante_ou_duracao_continua_descartada(
    descricao: str,
):
    assert exige_anos_de_experiencia(vaga(descricao=descricao))


def test_numero_de_anos_maior_que_o_limite_de_digitos_do_python_nao_derruba_o_filtro():
    descricao = f"Exigimos {'9' * 4301} anos de experiência na área."

    assert not exige_anos_de_experiencia(vaga(descricao=descricao))


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio em Técnico em Eletrônica",
        "Estagiário de Engenharia Mecânica",
        "Estágio Financeiro - Novo Hamburgo/RS",
        "Estagio Jurídico",
        "ESTÁGIO SUPERIOR - ENGENHARIA DE MANUFATURA",
        "Estagiário(a) de Treinamento e Desenvolvimento",
        "Estagiário de R&S",
        "Estágio em Turismo - 619",
        "Estágio em Arquitetura e Urbanismo",
        "Estagiário de Recrutamento e Seleção",
    ],
)
def test_descarta_titulo_de_outra_area(titulo: str):
    assert fora_da_area_do_curso(vaga(titulo=titulo), perfil())


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio em Desenvolvimento de Software",
        "Estágio em Ciência de Dados",
        "Estagiário de TI - Suporte e Redes",
        "Estágio - Engenharia de Software",
        "Estágio em Engenharia da Computação",
    ],
)
def test_mantem_titulo_de_computacao(titulo: str):
    assert not fora_da_area_do_curso(vaga(titulo=titulo), perfil())


@pytest.mark.parametrize(
    "titulo",
    [
        "Estagiário(a) de T.I.",
        "Estágio em Ti - Infraestrutura",
        "Estagiário DevOps",
        "Estágio | Redes de Computadores, Sistemas de Informação",
        "Estágio Python",
        "Estágio Em Desenvolvimento Java - Recrutamento Aberto",
        "Estagiário - Arquitetura de Ti Vaga Afirmativa",
    ],
)
def test_reconhece_area_de_tecnologia_no_titulo(titulo: str):
    assert not fora_da_area_do_curso(vaga(titulo=titulo, descricao="Sem detalhes."), perfil())


@pytest.mark.parametrize(
    "titulo",
    [
        "Estagiário",
        "Programa de Estágio 2026.2",
        "Estágio de Hotelaria",
        "Estagiário de Endomarketing",
        "Estágio em Turismo",
    ],
)
def test_descarta_titulo_generico_sem_tecnologia_na_descricao(titulo: str):
    descricao = "Vaga para estudantes. Auxiliar a equipe nas rotinas do setor."
    assert fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil())


@pytest.mark.parametrize(
    "descricao",
    [
        "Buscamos estudantes de Ciência da Computação ou Sistemas de Informação.",
        "Atuar no desenvolvimento de software em Python.",
        "Apoiar o time de suporte técnico e help desk.",
        "Conhecimento em banco de dados e SQL.",
    ],
)
def test_mantem_titulo_generico_quando_descricao_e_de_tecnologia(descricao: str):
    assert not fora_da_area_do_curso(
        vaga(titulo="Programa de Estágio", descricao=descricao), perfil()
    )


def test_titulo_de_outra_area_e_descartado_mesmo_com_descricao_de_tecnologia():
    descricao = "Desejável conhecimento em programação em Python."
    assert fora_da_area_do_curso(
        vaga(titulo="Estágio em Eletrônica", descricao=descricao), perfil()
    )


@pytest.mark.parametrize(
    ("curso", "titulo"),
    [
        ("Direito", "Estagiário de Direito"),
        ("Ciências Contábeis", "Estagiário de contabilidade"),
        ("Publicidade e Propaganda", "Estagiário de marketing"),
        ("Psicologia", "Estágio em Recursos Humanos"),
        ("Logística", "Estágio em Logística"),
        ("Enfermagem", "Estagiário de Enfermagem"),
    ],
)
def test_mantem_a_vaga_da_area_do_curso_de_quem_nao_e_de_computacao(curso: str, titulo: str):
    assert not fora_da_area_do_curso(vaga(titulo=titulo), perfil(curso=curso))


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio em Ciências Jurídicas",
        "ESTÁGIO CIENCIAS JURIDICAS",
        "Estágio: Assessorias Jurídicas",
    ],
)
def test_plural_de_juridica_no_titulo_mantem_a_vaga_para_quem_e_de_direito(titulo: str):
    assert not fora_da_area_do_curso(vaga(titulo=titulo), perfil(curso="Direito"))
    assert fora_da_area_do_curso(vaga(titulo=titulo), perfil())


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio Comercial - Pessoas Jurídicas",
        "Estágio Comercial - Pessoas  Jurídicas",
        "Estágio em Crédito para Pessoa Jurídica",
        "Estágio Fiscal – Obrigações de Pessoas Jurídicas",
        "Estágio Atendimento Pessoas Físicas e Jurídicas",
    ],
)
def test_pessoa_juridica_no_titulo_nao_e_sinal_de_direito(titulo: str):
    assert fora_da_area_do_curso(vaga(titulo=titulo), perfil(curso="Direito"))


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio Pessoas Jurídicas",
        "Estágio Pessoas  Jurídicas",
        "Estágio Pessoas\tJurídicas",
        "Estágio Pessoas Físicas e Jurídicas",
        "Estágio Pessoa-Jurídica",
        "Estágio em Contas Jurídicas",
    ],
)
def test_pessoa_juridica_no_titulo_nao_veta_vaga_de_outra_area(titulo: str):
    assert not titulo_e_de_outra_area(normalizar(titulo), "financas")


def test_pessoas_juridicas_na_descricao_nao_mantem_vaga_para_quem_e_de_direito():
    atendimento = vaga(
        titulo="Estágio em Atendimento",
        descricao="Atividades: atendimento a pessoas físicas e jurídicas.",
    )

    assert fora_da_area_do_curso(atendimento, perfil(curso="Direito"))


def test_pessoa_juridica_no_singular_na_descricao_nao_mantem_vaga_para_quem_e_de_direito():
    generico = vaga(
        titulo="Programa de Estágio", descricao="Área de atendimento a pessoa jurídica."
    )

    assert fora_da_area_do_curso(generico, perfil(curso="Direito"))


def test_espaco_duplo_no_titulo_nao_esconde_o_curso():
    contabil = vaga(titulo="Estágio em Ciências  Contábeis", descricao="Sem detalhes.")

    assert not fora_da_area_do_curso(contabil, perfil(curso="Ciências Contábeis"))


def test_quebra_de_linha_no_nome_do_curso_ainda_conta_como_citacao():
    descricao = "Requisitos: cursando Administração ou Ciências\nContábeis."

    assert menciona_o_curso(normalizar(descricao), "Ciências Contábeis")


@pytest.mark.parametrize(
    "titulo",
    ["Estágio em Desenvolvimento de Software", "Estagiário de TI", "Estagiário Programador"],
)
def test_descarta_vaga_de_computacao_para_quem_e_de_outro_curso(titulo: str):
    assert fora_da_area_do_curso(vaga(titulo=titulo), perfil(curso="Direito"))


def test_curso_sem_area_conhecida_recebe_titulos_genericos_e_nao_os_de_area_alheia():
    exotico = perfil(curso="Agronomia")

    for titulo in ("Programa de Estágio 2026", "Estagiário", "Estágio em Agronomia"):
        assert not fora_da_area_do_curso(vaga(titulo=titulo), exotico)
    for titulo in ("Estagiário de Direito", "Estágio em Desenvolvimento de Software"):
        assert fora_da_area_do_curso(vaga(titulo=titulo), exotico)


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio RH - Dados",
        "Estágio em Comércio Exterior, Processos e Tecnologia",
        "Estagiário(a) em Pré-Venda de Soluções de TI",
        "Estágio em CRM | Digital",
        "Estagiário(a) de People & Culture (People Analytics)",
    ],
)
def test_titulo_com_sinal_de_computacao_e_mantido_mesmo_citando_outra_area(titulo: str):
    assert not fora_da_area_do_curso(vaga(titulo=titulo), perfil())


@pytest.mark.parametrize(
    ("curso", "titulo"),
    [
        ("Direito", "Estágio em Direito Civil"),
        ("Direito", "Estágio Jurídico - Direito Comercial"),
        ("Administração", "Estágio Administrativo Financeiro"),
        ("Ciências Contábeis", "Estágio Administrativo Financeiro"),
        ("Publicidade e Propaganda", "Estágio em Marketing Comercial"),
        ("Comércio Exterior", "Estágio em Marketing Comercial"),
        ("Psicologia", "Estágio de Comunicação e RH"),
        ("Publicidade e Propaganda", "Estágio - Produção de Conteúdo"),
        ("Pedagogia", "Estágio em Produção de Material Didático"),
        ("Engenharia Civil", "Estágio em Engenharia"),
        ("Pedagogia", "Estágio em Educação Infantil"),
        ("Enfermagem", "Estágio em Saúde"),
        ("Design Gráfico", "Estágio em Design Gráfico"),
        ("Engenharia de Software", "Estágio Front End"),
        ("Administração", "Estágio Back Office"),
        ("Ciências Contábeis", "Estágio em Compliance"),
    ],
)
def test_sinal_da_propria_area_vence_o_veto_de_outra(curso: str, titulo: str):
    assert not fora_da_area_do_curso(vaga(titulo=titulo), perfil(curso=curso))


@pytest.mark.parametrize(
    ("curso", "titulo", "descricao"),
    [
        (
            "Comunicação Social",
            "Estágio em Produção de Vídeo",
            "Atividades: apoio à equipe de marketing na edição de vídeos para redes sociais.",
        ),
        (
            "Publicidade e Propaganda",
            "Estagiário de Produção de Vídeos",
            "Requisitos: Premiere; desejável experiência com redes sociais.",
        ),
        ("Cinema e Audiovisual", "Estágio - Produção Vídeo", "Sem detalhes."),
        (
            "Direito",
            "Estágio em Responsabilidade Civil",
            "Atividades: apoio à equipe do contencioso na elaboração de petições.",
        ),
        ("Cinema e Audiovisual", "Estágio em Responsabilidade Civil", "Sem detalhes."),
    ],
)
def test_producao_de_video_e_responsabilidade_civil_nao_sao_vetadas_como_engenharia(
    curso: str, titulo: str, descricao: str
):
    assert not titulo_e_de_outra_area(normalizar(titulo), "marketing")
    assert not titulo_e_de_outra_area(normalizar(titulo), "direito")
    assert not fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil(curso=curso))


@pytest.mark.parametrize(
    ("curso", "titulo"),
    [
        ("Comunicação Social", "Estágio em Engenharia de Produção"),
        ("Comunicação Social", "Estágio em Produção"),
        ("Comunicação Social", "Estagiário de Produção Industrial"),
        ("Cinema e Audiovisual", "Estágio em Planejamento e Controle da Produção"),
        ("Direito", "Estágio em Engenharia Civil"),
        ("Direito", "Estágio em Construção Civil"),
        ("Cinema e Audiovisual", "Estágio em Obras - Construção Civil"),
    ],
)
def test_producao_e_civil_de_engenharia_continuam_vetados_para_outras_areas(
    curso: str, titulo: str
):
    assert fora_da_area_do_curso(
        vaga(titulo=titulo, descricao="Sem detalhes."), perfil(curso=curso)
    )


def test_producao_de_video_nao_e_titulo_de_engenharia_de_producao():
    producao_de_video = vaga(titulo="Estágio em Produção de Vídeo", descricao="Sem detalhes.")

    assert fora_da_area_do_curso(producao_de_video, perfil(curso="Engenharia de Produção"))


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio em Redes Sociais",
        "Estágio em Desenvolvimento de Pessoas",
        "Estágio em Suporte Administrativo",
        "Estágio em Automação Industrial",
        "Estágio em Publicidade Digital",
        "Estágio - Direito Digital",
        "Estagiário(a) de Treinamento e Desenvolvimento",
    ],
)
def test_palavra_curta_de_computacao_nao_puxa_vaga_de_outra_area(titulo: str):
    assert fora_da_area_do_curso(vaga(titulo=titulo, descricao="Sem detalhes."), perfil())


@pytest.mark.parametrize(
    ("curso", "titulo", "descricao"),
    [
        ("Direito", "Estágio em Enfermagem", "O estagiário terá direito a vale-transporte."),
        ("Comunicação", "Estágio em Desenvolvimento de Software", "Requisitos: boa comunicação."),
        ("Direito", "Estágio em Suporte Técnico", "Prestar suporte a todas as áreas da empresa."),
        ("Direito", "Estágio em Engenharia", "Estudantes de qualquer curso de engenharia."),
    ],
)
def test_nome_do_curso_solto_na_descricao_nao_mantem_a_vaga(
    curso: str, titulo: str, descricao: str
):
    assert fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil(curso=curso))


@pytest.mark.parametrize(
    ("curso", "titulo", "descricao"),
    [
        ("Direito", "Estágio Comercial", "Cursando Direito ou Administração."),
        (
            "Psicologia",
            "Estágio Financeiro",
            "Estudantes de Psicologia, Administração ou áreas afins.",
        ),
        ("Direito", "Estágio - Vaga pra ti", "Estudantes de Direito a partir do 5º período."),
    ],
)
def test_curso_citado_com_contexto_de_formacao_mantem_a_vaga(
    curso: str, titulo: str, descricao: str
):
    assert not fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil(curso=curso))


@pytest.mark.parametrize(
    ("curso", "descricao"),
    [
        ("Administração", "Cursos aceitos: Administração, Economia ou Contabilidade."),
        ("Economia", "Cursos aceitos: Administração, Economia ou Contabilidade."),
        ("Direito", "Formação acadêmica: Direito, a partir do 5º período."),
        ("Administração", "Formação desejada: - Administração de Empresas, Ensino Superior"),
        ("Marketing", "**Cursos desejáveis**: - Administração - Marketing - Publicidade"),
        (
            "Relações Internacionais",
            "Cursando graduação em: Administração, Relações Internacionais",
        ),
        ("Contabilidade", "Graduação em andamento: Administração, Ciências Contábeis."),
        ("Administração", "Graduação:Economia | Administração | Direito"),
        ("Administração", "Nível: superior Curso(s): Administração Período: a partir do 3º"),
        ("Administração", "Requisitos: estar cursando **Ensino Superior** em: Administração"),
    ],
)
def test_curso_listado_depois_de_rotulo_de_formacao_mantem_a_vaga(curso: str, descricao: str):
    assert menciona_o_curso(normalizar(descricao), curso)
    assert not fora_da_area_do_curso(
        vaga(titulo="Estagiário(a)", descricao=descricao), perfil(curso=curso)
    )


@pytest.mark.parametrize(
    ("curso", "titulo", "descricao"),
    [
        (
            "Recursos Humanos",
            "Estagiário(a)",
            "Formação acadêmica: não informado Salário: a combinar Cargo: estagiário"
            " Empresa: consultoria em recursos humanos Ramo: recursos humanos/recrutamento",
        ),
        (
            "Direito",
            "Estágio em Informática",
            "Formação acadêmica: não informado Salário: a combinar Cargo: estágio em direito",
        ),
        (
            "Logística",
            "Estagiário(a)",
            "Área de atuação da empresa: jurídico nosso cliente é uma empresa de logística",
        ),
        ("Administração", "Estagiário(a)", "Formação desejada: não informada Setor: administração"),
        (
            "Informática",
            "Estágio em Departamento Pessoal",
            "Conhecimentos e formação requeridos: noções de legislação; noções de informática",
        ),
        (
            "Comunicação",
            "Estágio em Tecnologia",
            "Estar no fim da graduação;Desejáveis: inglês para leitura;boa comunicação",
        ),
    ],
)
def test_rotulo_que_nao_e_de_formacao_continua_travando_a_citacao_do_curso(
    curso: str, titulo: str, descricao: str
):
    assert not menciona_o_curso(normalizar(descricao), curso)
    assert fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil(curso=curso))


def test_perfil_remoto_aceita_vaga_remota_de_outra_cidade():
    vaga_em_outra_cidade = vaga(localizacao="Salvador, Bahia", modalidade=Modalidade.REMOTO)
    assert not localizacao_incompativel(vaga_em_outra_cidade, perfil(modalidade=Modalidade.REMOTO))


def test_presencial_mantem_vaga_na_mesma_cidade():
    presencial = perfil(modalidade=Modalidade.PRESENCIAL, cidade="Rio de Janeiro, RJ")
    vaga_no_rio = vaga(localizacao="Rio de Janeiro, Rio de Janeiro")
    assert not localizacao_incompativel(vaga_no_rio, presencial)


@pytest.mark.parametrize(
    "localizacao",
    ["Salvador, Bahia", "Petrópolis, Rio de Janeiro", "Campinas, Estado de São Paulo", "Brasil"],
)
def test_presencial_descarta_vaga_em_outra_cidade(localizacao: str):
    presencial = perfil(modalidade=Modalidade.PRESENCIAL, cidade="Rio de Janeiro, RJ")
    assert localizacao_incompativel(vaga(localizacao=localizacao), presencial)


@pytest.mark.parametrize(
    "localizacao",
    ["Niterói, Rio de Janeiro", "São Gonçalo, Estado do Rio de Janeiro", "Duque de Caxias, RJ"],
)
def test_presencial_mantem_vaga_de_cidade_vizinha_da_mesma_regiao(localizacao: str):
    presencial = perfil(modalidade=Modalidade.PRESENCIAL, cidade="Rio de Janeiro, RJ")
    assert not localizacao_incompativel(vaga(localizacao=localizacao), presencial)


@pytest.mark.parametrize(
    "modalidade", [Modalidade.PRESENCIAL, Modalidade.HIBRIDO, Modalidade.INDIFERENTE]
)
def test_quem_mora_em_niteroi_recebe_vaga_presencial_do_rio(modalidade: Modalidade):
    de_niteroi = perfil(modalidade=modalidade, cidade="Niterói, RJ")
    no_rio = vaga(
        localizacao="Rio de Janeiro, Estado do Rio de Janeiro", descricao="Estágio presencial."
    )
    assert not localizacao_incompativel(no_rio, de_niteroi)


@pytest.mark.parametrize(
    "localizacao",
    ["Rio de Janeiro, Estado do Rio de Janeiro", "rio de janeiro", "RIO DE JANEIRO, RJ"],
)
def test_presencial_compara_apenas_a_cidade_ignorando_acentos_e_caixa(localizacao: str):
    presencial = perfil(modalidade=Modalidade.PRESENCIAL, cidade="Rio de Janeiro, RJ")
    assert not localizacao_incompativel(vaga(localizacao=localizacao), presencial)


@pytest.mark.parametrize(
    "descricao",
    [
        "Trabalho 100% remoto.",
        "Regime de home office.",
        "Fully remote position.",
        "Prestar suporte técnico presencial e remoto aos usuários.",
    ],
)
def test_presencial_descarta_vaga_de_outra_cidade_mesmo_com_texto_remoto(descricao: str):
    presencial = perfil(modalidade=Modalidade.PRESENCIAL, cidade="Rio de Janeiro, RJ")
    vaga_fora = vaga(localizacao="São Paulo, Estado de São Paulo", descricao=descricao)
    assert localizacao_incompativel(vaga_fora, presencial)


@pytest.mark.parametrize(
    "modalidade", [Modalidade.PRESENCIAL, Modalidade.HIBRIDO, Modalidade.INDIFERENTE]
)
def test_modalidade_so_e_avaliada_para_perfil_remoto(modalidade: Modalidade):
    vaga_presencial = vaga(descricao="Trabalho presencial na sede.")
    assert not modalidade_incompativel(vaga_presencial, perfil(modalidade=modalidade))


@pytest.mark.parametrize(
    "descricao",
    [
        "Trabalho presencial na sede.",
        "Atuação presencialmente em São Paulo.",
        "Modelo híbrido, 3 dias no escritório.",
        "Hybrid work model.",
        "On-site position.",
    ],
)
def test_remoto_descarta_vaga_presencial_ou_hibrida(descricao: str):
    assert modalidade_incompativel(vaga(descricao=descricao), perfil(modalidade=Modalidade.REMOTO))


@pytest.mark.parametrize(
    "descricao",
    ["Trabalho 100% remoto.", "Regime de home office.", "Fully remote position."],
)
def test_remoto_mantem_vaga_remota_de_qualquer_lugar(descricao: str):
    vaga_remota = vaga(localizacao="Lisboa, Portugal", descricao=descricao)
    assert not modalidade_incompativel(vaga_remota, perfil(modalidade=Modalidade.REMOTO))


@pytest.mark.parametrize("modalidade", [Modalidade.PRESENCIAL, Modalidade.HIBRIDO])
def test_remoto_descarta_pela_modalidade_informada_pela_fonte(modalidade: Modalidade):
    vaga_com_texto_remoto = vaga(descricao="Trabalho remoto.", modalidade=modalidade)
    assert modalidade_incompativel(vaga_com_texto_remoto, perfil(modalidade=Modalidade.REMOTO))


def test_remoto_mantem_vaga_marcada_como_remota_pela_fonte_mesmo_com_texto_presencial():
    vaga_remota = vaga(descricao="Escritório presencial em SP.", modalidade=Modalidade.REMOTO)
    assert not modalidade_incompativel(vaga_remota, perfil(modalidade=Modalidade.REMOTO))


def test_presencial_descarta_vaga_marcada_como_remota_pela_fonte_em_outra_cidade():
    presencial = perfil(modalidade=Modalidade.PRESENCIAL, cidade="Rio de Janeiro, RJ")
    vaga_remota = vaga(localizacao="Salvador, Bahia", modalidade=Modalidade.REMOTO)
    assert localizacao_incompativel(vaga_remota, presencial)


def test_remoto_mantem_vaga_sem_modalidade_informada():
    sem_modalidade = vaga(localizacao="São Paulo, São Paulo", descricao="Vaga de estágio em TI.")
    assert not modalidade_incompativel(sem_modalidade, perfil(modalidade=Modalidade.REMOTO))


def test_remoto_mantem_vaga_que_menciona_presencial_e_remoto():
    ambigua = vaga(descricao="Presencial ou remoto, a combinar.")
    assert not modalidade_incompativel(ambigua, perfil(modalidade=Modalidade.REMOTO))


def test_filtrar_remove_apenas_vagas_com_motivo_de_descarte():
    limpa = vaga(titulo="Estágio em Desenvolvimento")
    nao_estagio = vaga(titulo="Analista de Suporte")
    com_senioridade = vaga(titulo="Estagiário Pleno")
    com_experiencia = vaga(titulo="Estágio em Dados", descricao="Mínimo 3 anos de experiência.")
    em_outra_cidade = vaga(titulo="Estágio em Redes", localizacao="Salvador, Bahia")
    presencial = perfil(modalidade=Modalidade.PRESENCIAL, cidade="Rio de Janeiro, RJ")

    resultado = filtrar(
        [nao_estagio, limpa, com_senioridade, com_experiencia, em_outra_cidade], presencial
    )

    assert resultado == [limpa]


def test_filtrar_para_perfil_remoto_remove_presencial_e_mantem_sem_modalidade():
    remota = vaga(
        titulo="Estágio Dev", localizacao="Lisboa, Portugal", descricao=f"100% remoto. {BENEFICIOS}"
    )
    sem_modalidade = vaga(titulo="Estágio Dev")
    presencial = vaga(titulo="Estágio Dev", descricao=f"Trabalho presencial. {BENEFICIOS}")

    resultado = filtrar([remota, sem_modalidade, presencial], perfil(modalidade=Modalidade.REMOTO))

    assert resultado == [remota, sem_modalidade]


def test_filtrar_preserva_ordem_e_aceita_lista_vazia():
    primeira = vaga(titulo="Estágio em TI A")
    segunda = vaga(titulo="Estágio em TI B")

    assert filtrar([], perfil()) == []
    assert filtrar([segunda, primeira], perfil()) == [segunda, primeira]


@pytest.mark.parametrize(
    ("curso", "titulo", "descricao"),
    [
        ("Administração", "Estágio Financeiro", "Aceita Administração ou Economia."),
        ("Administração", "Estágio em Recursos Humanos", "Cursando Administração ou Psicologia."),
        (
            "Ciência da Computação",
            "Estágio em Software para Laboratório",
            "Cursando Ciência da Computação. Python.",
        ),
        ("Direito", "Estágio Comercial", "Aceita qualquer curso."),
    ],
)
def test_titulo_de_outra_area_nao_veta_curso_mencionado(curso, titulo, descricao):
    assert not fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil(curso=curso))


@pytest.mark.parametrize(
    "titulo",
    ["Desenvolvimento de Software para Laboratório", "Estágio em Laboratório de Inovação"],
)
def test_laboratorio_no_titulo_nao_veta_vaga_de_computacao(titulo: str):
    descricao = "Desenvolver sistemas em Python e APIs web para a equipe de pesquisa."
    assert not fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil())


@pytest.mark.parametrize(
    ("curso", "descricao"),
    [
        ("Direito", "Contratação ao final do estágio, com direito a bolsas de estudo."),
        ("Direito", "Nascemos para ser o braço direito das pessoas. Atividades: análise de dados."),
        (
            "Recursos Humanos",
            "Empresa: ABRH Consultoria em Recursos Humanos. Ramo: recursos humanos/recrutamento."
            " Atividades: suporte técnico de TI.",
        ),
        (
            "Economia",
            "Movemos o mercado financeiro para o futuro. Atividades: desenvolvimento em Java.",
        ),
        (
            "Marketing",
            "Você vai trabalhar com equipes multidisciplinares como marketing e compras.",
        ),
    ],
)
def test_termo_da_area_em_texto_institucional_nao_mantem_titulo_generico(curso, descricao):
    assert fora_da_area_do_curso(
        vaga(titulo="Estagiário(a)", descricao=descricao), perfil(curso=curso)
    )


@pytest.mark.parametrize(
    ("curso", "descricao"),
    [
        (
            "Engenharia Civil",
            "Requisitos: estar cursando engenharia mecânica ou engenharia de produção.",
        ),
        ("Economia", "Você vai atuar na área financeira, apoiando contas a pagar e a receber."),
        ("Administração", "Responsabilidades: apoio nas rotinas administrativas do setor."),
        ("Recursos Humanos", "Atividades: apoiar o time de recrutamento e seleção."),
        ("Engenharia Civil", "Desejável conhecimento em AutoCAD."),
    ],
)
def test_termo_da_area_em_requisito_ou_atuacao_mantem_titulo_generico(curso, descricao):
    assert not fora_da_area_do_curso(
        vaga(titulo="Estagiário(a)", descricao=descricao), perfil(curso=curso)
    )


@pytest.mark.parametrize("modalidade", [Modalidade.HIBRIDO, Modalidade.INDIFERENTE])
@pytest.mark.parametrize(
    "descricao",
    ["Estágio presencial na escola.", "Sem detalhes.", "Modelo híbrido, 3 dias no escritório."],
)
def test_hibrido_e_indiferente_descartam_vaga_de_outra_cidade_que_nao_admite_remoto(
    modalidade: Modalidade, descricao: str
):
    do_rio = perfil(modalidade=modalidade, cidade="Rio de Janeiro, RJ")
    em_palhoca = vaga(localizacao="Palhoça, Santa Catarina", descricao=descricao)

    assert localizacao_incompativel(em_palhoca, do_rio)


@pytest.mark.parametrize("modalidade", [Modalidade.HIBRIDO, Modalidade.INDIFERENTE])
def test_hibrido_e_indiferente_mantem_vaga_remota_de_outra_cidade_e_qualquer_vaga_da_propria(
    modalidade: Modalidade,
):
    do_rio = perfil(modalidade=modalidade, cidade="Rio de Janeiro, RJ")

    assert not localizacao_incompativel(
        vaga(localizacao="São Paulo, São Paulo", descricao="Trabalho 100% remoto."), do_rio
    )
    assert not localizacao_incompativel(
        vaga(
            localizacao="São Paulo, São Paulo",
            descricao="Sem detalhes.",
            modalidade=Modalidade.REMOTO,
        ),
        do_rio,
    )
    assert not localizacao_incompativel(
        vaga(localizacao="Rio de Janeiro, Rio de Janeiro", descricao="Estágio presencial."), do_rio
    )


@pytest.mark.parametrize(
    "titulo",
    [
        "Estagio de Mestrado em Economia, Contabilidade, Engenharia",
        "Estágio de Mestrado em Meteorologia - EPE/RJ",
        "Estágio para doutorandos em Química",
        "Estágio de Pós-Graduação em Direito",
        "Estágio para Pós-Graduandos em Economia",
        "Estágio de Mestrado em Tecnologia da Informação",
        "Estágio de Doutorado - Pós-Graduação em Engenharia",
        "Estágio de Mestrado no Hospital Universitário",
        "Estágio de Mestrado em Engenharia - Graduação concluída",
        "Estágio docente para mestrandos da graduação em Letras",
    ],
)
def test_estagio_restrito_a_pos_graduacao_e_descartado(titulo: str):
    assert exige_pos_graduacao(vaga(titulo=titulo))
    assert deve_descartar(vaga(titulo=titulo), perfil(curso="Economia"))


@pytest.mark.parametrize("titulo", ["Estágio em Economia", "Estágio em Direito - Graduação"])
def test_estagio_de_graduacao_nao_e_confundido_com_pos(titulo: str):
    assert not exige_pos_graduacao(vaga(titulo=titulo))


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio em Economia - Graduação ou Pós-Graduação",
        "Programa de Estágio - Graduação e Pós-Graduação",
        "Estágio em Economia (graduação ou pós-graduação)",
        "Estágio para Graduandos e Mestrandos em Economia",
        "Estágio para universitários e pós-graduandos",
        "Estágio de Nível Superior ou Mestrado em Economia",
    ],
)
def test_estagio_que_tambem_aceita_graduacao_nao_e_descartado_como_pos(titulo: str):
    assert not exige_pos_graduacao(vaga(titulo=titulo))
    assert motivo_do_descarte(vaga(titulo=titulo), perfil(curso="Economia")) != (
        "exige_pos_graduacao"
    )


@pytest.mark.parametrize("titulo", ["Estágio: Administrativa", "Estágio Administrativo"])
def test_titulo_administrativo_sem_sinal_da_area_do_perfil_e_descartado(titulo: str):
    descricao = "Apoio em rotinas administrativas; conhecimento em informática."

    assert fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil())
    assert fora_da_area_do_curso(vaga(titulo=titulo, descricao=descricao), perfil(curso="Direito"))


@pytest.mark.parametrize(
    ("titulo", "curso"),
    [
        ("Pessoa Estagiária Administrativa de Tecnologia", "Engenharia de Software"),
        ("Estágio Administrativo Financeiro", "Ciências Econômicas"),
        ("Estágio Administrativo - RH", "Recursos Humanos"),
        ("Estágio Administrativo", "Administração"),
    ],
)
def test_titulo_administrativo_com_sinal_da_propria_area_continua(titulo: str, curso: str):
    assert not fora_da_area_do_curso(
        vaga(titulo=titulo, descricao="Sem detalhes."), perfil(curso=curso)
    )


@pytest.mark.parametrize(
    "titulo",
    [
        "VAGA DE ESTÁGIO PARA ESTUDANTES DE ENSINO MÉDIO",
        "Estágio de Ensino Médio - Nova Iguaçu",
        "ESTÁGIO - Ensino Médio - Recrutamento Aberto",
        "Estagiário Administrativo Financeiro - Estudantes Ensino Médio",
        "Jovem Aprendiz e Estagiário em Supermercado",
        "Estágio em Marketing para estudantes de ensino médio - Meta Ads",
    ],
)
def test_estagio_para_ensino_medio_ou_aprendiz_nao_vai_a_universitario(titulo: str):
    assert exige_ensino_medio(vaga(titulo=titulo))
    assert deve_descartar(vaga(titulo=titulo), perfil(curso="Pedagogia"))
    assert deve_descartar(vaga(titulo=titulo), perfil(curso="Administração"))


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio Nível Médio e Superior :: Agência Itaúba",
        "Estagiário Pedagogia - Ensino Fundamental I",
        "Estágio em Pedagogia - Ensino Médio e Superior",
        "Estágio para estudantes de ensino médio ou tecnólogo",
        "Estágio para estudantes de ensino médio ou graduandos",
    ],
)
def test_estagio_que_tambem_aceita_superior_continua(titulo: str):
    assert not exige_ensino_medio(vaga(titulo=titulo))


@pytest.mark.parametrize(
    "titulo",
    [
        "VAGA DE ESTÁGIO PARA ESTUDANTES DE ENSINO TÉCNICO EM ADMINISTRAÇÃO*",
        "Estágio para alunos do curso técnico em Administração",
        "Estágio para estudantes de técnico em administração",
        "Estágio Curso Técnico em Administração",
        "Estágio Nível Técnico - Administração",
        "Estagiário Administrativo - Nível Técnico",
        "Vaga de estágio para estudantes de ensino técnico",
        "Estágio para estudantes de ensino técnico - Google Ads",
        "Estágio de Nível Técnico em Administração",
        "Vaga de estágio para alunos técnicos em Administração",
    ],
)
def test_estagio_para_estudantes_de_ensino_tecnico_nao_vai_a_graduando(titulo: str):
    for curso in ("Administração", "Pedagogia"):
        assert motivo_do_descarte(vaga(titulo=titulo), perfil(curso=curso)) == (
            "exige_ensino_tecnico"
        )


@pytest.mark.parametrize(
    "titulo",
    [
        "VAGA DE ESTÁGIO PARA ESTUDANTES DE ENSINO TÉCNICO OU SUPERIOR EM ADMINISTRAÇÃO/BARRA",
        "Estágio em Técnico ou Superior em Administração, Logistica ou Edificações",
        "Estágio para Ensino Técnico ou Tecnólogo em Administração",
        "Estágio Curso Técnico ou Graduação em Administração",
        "Estágio para estudantes de ensino técnico ou universitários",
        "Estágio Técnico em Administração - Crea Rj",
        "Estágio Técnico",
        "Estagiário Técnico",
        "Estágio Técnico em Segurança do Trabalho",
        "Estagiário de Suporte Técnico",
        "Técnico(a) de Laboratório - Estágio",
        "Estagiário(a) Técnico(a) (Centro de Inovação e",
        "Estágio em Técnico de Informática - Barra da",
        "Estágio para estudantes de curso técnico ou graduandos em Administração",
        "Estágio para estudantes de curso técnico ou bacharelado em Administração",
        "Estágio para alunos de ensino técnico ou licenciatura",
        "Estágio para Ensino Técnico ou CST em Logística",
        "Estágio para estudantes de ensino técnico ou CST em Logística",
        "Vaga de estágio para estudantes de técnico em TI ou ADS",
        "Estágio em Tecnologia - estudantes de técnico em TI ou ADS",
        "Estágio de apoio a alunos do ensino técnico",
        "Estágio de docência para alunos do curso técnico",
        "Secretaria Escolar - atendimento a alunos do ensino técnico",
        "Estágio em TI - Inglês nível técnico",
        "Estágio para estudantes de Técnicas de Enfermagem",
        "Estágio para estudantes de técnica vocal",
        "Estágio para estudantes de técnicas de vendas",
    ],
)
def test_titulo_tecnico_ambiguo_ou_que_tambem_aceita_superior_continua(titulo: str):
    anuncio = vaga(titulo=titulo)
    de_administracao = perfil(curso="Administração")

    assert not exige_ensino_tecnico(anuncio, de_administracao)
    assert motivo_do_descarte(anuncio, de_administracao) != "exige_ensino_tecnico"


def test_quem_faz_curso_tecnico_recebe_vaga_de_ensino_tecnico():
    anuncio = vaga(
        titulo="VAGA DE ESTÁGIO PARA ESTUDANTES DE ENSINO TÉCNICO EM ADMINISTRAÇÃO*",
        descricao=f"Atendimento ao cliente e vendas. {BENEFICIOS}",
    )
    tecnico = perfil(curso="Técnico em Administração", modalidade=Modalidade.PRESENCIAL)

    assert not deve_descartar(anuncio, tecnico)


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio Técnico em Segurança do Trabalho - Barra",
        "Estagio em Segurança do Trabalho- Nível Superior - Matriz (Rio de Janeiro)",
    ],
)
def test_seguranca_do_trabalho_nao_e_vaga_de_computacao(titulo: str):
    assert fora_da_area_do_curso(vaga(titulo=titulo, descricao="Sem detalhes."), perfil())


def test_seguranca_da_informacao_continua_sendo_de_computacao():
    assert not fora_da_area_do_curso(
        vaga(titulo="Estágio em Segurança da Informação", descricao="Sem detalhes."), perfil()
    )


def test_mencao_ao_curso_em_outra_frase_nao_conta_como_formacao():
    descricao = (
        "Consultoria de recursos humanos busca estagiário na área de gestão financeira "
        "em Rio de Janeiro (Barra da Tijuca). O grupo é uma empresa especializada em "
        "soluções criativas para marketing e comunicação."
    )
    assert not menciona_o_curso(normalizar(descricao), "Marketing")
    assert deve_descartar(
        vaga(titulo="Estagiário na Área de Gestão Financeira", descricao=descricao),
        perfil(curso="Marketing"),
    )


def test_mencao_ao_curso_na_frase_da_formacao_continua_valendo():
    descricao = (
        f"Requisitos: cursando Administração, Marketing ou Economia. Desejável Excel. {BENEFICIOS}"
    )
    assert menciona_o_curso(normalizar(descricao), "Marketing")
    assert not deve_descartar(
        vaga(titulo="Estagiário na Área de Gestão Financeira", descricao=descricao),
        perfil(curso="Marketing"),
    )


@pytest.mark.parametrize("curso", ["Ciências Contábeis", "Contabilidade"])
def test_curso_citado_pelo_nome_que_o_catalogo_converte_mantem_a_vaga(curso: str):
    descricao = "Requisitos: cursando Administração ou Ciências Contábeis."

    assert menciona_o_curso(normalizar(descricao), curso)
    assert not fora_da_area_do_curso(
        vaga(titulo="Estagiário Administrativo", descricao=descricao), perfil(curso=curso)
    )


def test_economia_reconhece_ciencias_economicas_no_anuncio():
    descricao = "Estudantes de Ciências Econômicas a partir do 3º período."

    assert menciona_o_curso(normalizar(descricao), "Economia")


def test_sigla_curta_do_curso_nao_conta_como_citacao():
    descricao = "Estudantes de todas as áreas que saibam trabalhar bem entre si."

    assert not menciona_o_curso(normalizar(descricao), "Sistemas de Informação")


def test_remoto_descarta_vaga_de_outra_cidade_sem_sinal_de_remoto():
    fortaleza = vaga(
        titulo="Estágio em Administração",
        descricao="Auxiliar nas rotinas administrativas.",
        localizacao="Fortaleza, Ceará",
    )
    assert localizacao_incompativel(fortaleza, perfil(Modalidade.REMOTO))
    assert deve_descartar(fortaleza, perfil(Modalidade.REMOTO, curso="Administração"))


def test_remoto_mantem_vaga_de_outra_cidade_que_admite_remoto_e_qualquer_da_propria():
    remoto = perfil(Modalidade.REMOTO)
    assert not localizacao_incompativel(
        vaga(localizacao="Fortaleza, Ceará", descricao="Trabalho em home office."), remoto
    )
    assert not localizacao_incompativel(
        vaga(localizacao="Brasil", modalidade=Modalidade.REMOTO), remoto
    )
    assert not localizacao_incompativel(vaga(localizacao="Rio de Janeiro, Rio de Janeiro"), remoto)


GRAFIAS_DE_TRABALHO_REMOTO = [
    f"Trabalho em home-office. {BENEFICIOS}",
    f"Modelo home - office, com encontros mensais na sede. {BENEFICIOS}",
    f"Regime de teletrabalho. {BENEFICIOS}",
    f"Contrato em tele-trabalho. {BENEFICIOS}",
]


@pytest.mark.parametrize(
    "modalidade", [Modalidade.HIBRIDO, Modalidade.INDIFERENTE, Modalidade.REMOTO]
)
@pytest.mark.parametrize("descricao", GRAFIAS_DE_TRABALHO_REMOTO)
def test_home_office_com_hifen_e_teletrabalho_admitem_remoto_em_outra_cidade(
    modalidade: Modalidade, descricao: str
):
    do_rio = perfil(modalidade=modalidade, cidade="Rio de Janeiro, RJ")
    em_fortaleza = vaga(localizacao="Fortaleza, Ceará", descricao=descricao)

    assert motivo_do_descarte(em_fortaleza, do_rio) is None


@pytest.mark.parametrize("descricao", GRAFIAS_DE_TRABALHO_REMOTO)
def test_home_office_com_hifen_e_teletrabalho_nao_levam_vaga_distante_a_quem_e_presencial(
    descricao: str,
):
    presencial = perfil(modalidade=Modalidade.PRESENCIAL, cidade="Rio de Janeiro, RJ")
    em_fortaleza = vaga(localizacao="Fortaleza, Ceará", descricao=descricao)

    assert motivo_do_descarte(em_fortaleza, presencial) == "localizacao_incompativel"


def test_presencial_com_dia_de_home_office_com_hifen_nao_e_incompativel_com_perfil_remoto():
    parcial = vaga(descricao="Presencial na sede, com um dia de home-office por semana.")

    assert not modalidade_incompativel(parcial, perfil(modalidade=Modalidade.REMOTO))


@pytest.mark.parametrize(
    "descricao",
    [
        f"Domínio do pacote Office. Atendimento em home care. {BENEFICIOS}",
        f"Conhecimento em Office 365; vaga para a sede. {BENEFICIOS}",
        f"Trabalho em equipe e boa comunicação. {BENEFICIOS}",
    ],
)
def test_office_ou_home_soltos_nao_admitem_remoto_em_outra_cidade(descricao: str):
    hibrido = perfil(modalidade=Modalidade.HIBRIDO, cidade="Rio de Janeiro, RJ")
    em_fortaleza = vaga(localizacao="Fortaleza, Ceará", descricao=descricao)

    assert motivo_do_descarte(em_fortaleza, hibrido) == "localizacao_incompativel"


VAGA_EXCLUSIVA_PARA_PCD = "Processo seletivo exclusivo para pessoas com deficiência. Python e SQL."


def test_quem_nao_e_pcd_nao_recebe_vaga_exclusiva_para_pcd():
    exclusiva = vaga(descricao=VAGA_EXCLUSIVA_PARA_PCD)
    nao_e_pcd = perfil().model_copy(update={"pessoa_com_deficiencia": False})

    assert motivo_do_descarte(exclusiva, nao_e_pcd) == "exclusiva_para_pcd"


@pytest.mark.parametrize("resposta", [True, None])
def test_pcd_e_quem_nao_informou_continuam_recebendo_vaga_exclusiva_para_pcd(resposta):
    exclusiva = vaga(descricao=VAGA_EXCLUSIVA_PARA_PCD)
    respondido = perfil().model_copy(update={"pessoa_com_deficiencia": resposta})

    assert motivo_do_descarte(exclusiva, respondido) is None


@pytest.mark.parametrize(
    "descricao",
    [
        f"Vaga afirmativa para mulheres, pessoas negras e PCD. Python e SQL. {BENEFICIOS}",
        f"Pessoas com deficiência são bem-vindas. Python e SQL. {BENEFICIOS}",
    ],
)
def test_quem_nao_e_pcd_continua_recebendo_vaga_afirmativa_ou_inclusiva(descricao):
    nao_e_pcd = perfil().model_copy(update={"pessoa_com_deficiencia": False})

    assert motivo_do_descarte(vaga(descricao=descricao), nao_e_pcd) is None


@pytest.mark.parametrize(
    "titulo",
    [
        "ESTAGIARIO EM ADMINISTRAÇÃO - RJ",
        "Estágio em Administração",
        "Estágio em Administração de Empresas",
        "Estágio em Finanças",
        "Estágio em Economia",
        "Estágio em Gestão de Pessoas",
        "Estágio em Arquitetura",
    ],
)
def test_descarta_titulo_que_nomeia_outra_area_pelo_substantivo(titulo: str):
    assert fora_da_area_do_curso(vaga(titulo=titulo), perfil())


@pytest.mark.parametrize(
    "titulo",
    [
        "Estágio em Administração de Banco de Dados",
        "Estágio em Administração de Redes",
        "Estágio em Administração de Sistemas",
        "Estágio em Arquitetura de Software",
        "Estágio em Arquitetura de Dados",
    ],
)
def test_mantem_titulo_de_computacao_que_usa_a_palavra_de_outra_area(titulo: str):
    assert not fora_da_area_do_curso(vaga(titulo=titulo), perfil())


@pytest.mark.parametrize(
    ("curso", "titulo"),
    [
        ("Administração", "Estágio em Administração"),
        ("Ciências Econômicas", "Estágio em Economia"),
        ("Arquitetura e Urbanismo", "Estágio em Arquitetura"),
    ],
)
def test_substantivo_da_propria_area_nao_descarta(curso: str, titulo: str):
    assert not fora_da_area_do_curso(vaga(titulo=titulo), perfil(curso=curso))


def test_vaga_de_administracao_que_cita_dados_e_ia_nao_vai_para_computacao():
    descricao = (
        "Apoiar na análise de dados do quadro de associados. Atualizar planilhas e "
        "relatórios gerenciais. Colaborar em iniciativas de automação de processos e "
        "criação de agentes de IA. Formação Acadêmica: Não informado."
    )
    da_vaga = vaga(titulo="ESTAGIARIO EM ADMINISTRAÇÃO - RJ", descricao=descricao)
    assert motivo_do_descarte(da_vaga, perfil()) == "fora_da_area_do_curso"
    assert not fora_da_area_do_curso(da_vaga, perfil(curso="Administração"))


@pytest.mark.parametrize(
    "empresa",
    [
        "Empresa não informada",
        "Confidencial",
        "CONFIDENCIAL",
        "Empresa Confidencial",
        "Empresa com nome confidencial",
        "",
        "  ",
    ],
)
def test_vaga_sem_empresa_identificada_e_descartada(empresa: str):
    assert motivo_do_descarte(vaga(empresa=empresa), perfil()) == "empresa_nao_identificada"


@pytest.mark.parametrize(
    "empresa", ["Coritiba Sociedade Anônima Do Futebol", "Confiança Seguros", "Nubank"]
)
def test_empresa_com_nome_proprio_nao_e_descartada(empresa: str):
    assert motivo_do_descarte(vaga(empresa=empresa), perfil()) is None


@pytest.mark.parametrize(
    ("titulo", "descricao"),
    [
        ("Estágio Administrativo", "Estágio Administrativo -"),
        ("Estágio em Informática", "Estágio em Informática -"),
        (
            "Estágio Técnico em Logística ou Administração",
            "Estágio Técnico em Logística ou Administração -",
        ),
        ("Estágio de TI", "...Estágio de TI - TI"),
        ("Estágio em Administração", ""),
        ("Estágio em Administração", "Vaga de estágio em administração no centro."),
    ],
)
def test_anuncio_cuja_descricao_so_repete_o_titulo_e_descartado(titulo: str, descricao: str):
    da_vaga = vaga(titulo=titulo, descricao=descricao)
    assert anuncio_sem_descricao(da_vaga)
    assert motivo_do_descarte(da_vaga, perfil(curso="Administração")) == "anuncio_sem_descricao"


@pytest.mark.parametrize(
    ("titulo", "descricao"),
    [
        (
            "Estagiário Ciências Contábeis - Sem Experiência - (Escritório Contabilidade)",
            "Estagiário Ciências Contábeis - Setor contabilidade, Entrega e saída de nota fiscal "
            "Controle financeiro Cursando ciências contábeis CNVAGAS",
        ),
        (
            "Estagiário de Tecnologia da Informação",
            "Trabalhar com parte de infraestrutura de Ti. Análise de sistemas e suporte "
            "tecnológico. Benefícios: Vale Transporte, Assistência Médica",
        ),
    ],
)
def test_descricao_curta_com_informacao_alem_do_titulo_continua(titulo: str, descricao: str):
    assert not anuncio_sem_descricao(vaga(titulo=titulo, descricao=descricao))


def test_vaga_sem_empresa_e_sem_descricao_conta_como_empresa_nao_identificada():
    da_vaga = vaga(
        titulo="Estágio em Administração",
        descricao="Estágio em Administração -",
        empresa="Empresa não informada",
    )
    assert motivo_do_descarte(da_vaga, perfil(curso="Administração")) == "empresa_nao_identificada"
