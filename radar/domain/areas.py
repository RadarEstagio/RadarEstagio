import re
import unicodedata
from dataclasses import dataclass

COMPUTACAO = "computacao"


@dataclass(frozen=True)
class Area:
    nome: str
    cursos: tuple[str, ...]
    titulo: str
    exclusao: str
    descricao: str
    termos_de_busca: tuple[str, ...]
    subareas: tuple[tuple[str, str], ...]
    cursos_intercambiaveis: bool = False
    habilidades: tuple[str, ...] = ()
    cursos_sugeridos: tuple[str, ...] = ()


JURIDICO_FORA_DE_PESSOA_JURIDICA = (
    r"(?<!pessoa )(?<!pessoas )(?<!pessoa-)(?<!pessoas-)(?<!fisica e )(?<!fisicas e )"
    r"(?<!contas )juridic[ao]"
)


AREAS = (
    Area(
        nome=COMPUTACAO,
        cursos_sugeridos=(
            "Ciência da Computação",
            "Engenharia de Software",
            "Análise e Desenvolvimento de Sistemas",
            "Sistemas de Informação",
            "Ciência de Dados",
        ),
        habilidades=(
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
        ),
        cursos=(
            "computacao",
            "ciencia da computacao",
            "engenharia da computacao",
            "engenharia de computacao",
            "gestao da tecnologia da informacao",
            "gestao de tecnologia da informacao",
            "engenharia de software",
            "sistemas de informacao",
            "analise e desenvolvimento de sistemas",
            "analise de sistemas",
            "desenvolvimento de sistemas",
            "sistemas para internet",
            "ciencia de dados",
            "engenharia de dados",
            "banco de dados",
            "tecnologia da informacao",
            "informatica",
            "redes de computadores",
            "seguranca da informacao",
            "jogos digitais",
            "inteligencia artificial",
            "gestao de ti",
            "seguranca cibernetica",
            "engenharia de sistemas",
            "sistema de informacao",
        ),
        titulo=(
            r"(?<!pra )(?<!para )ti|t\.i\.?|tech(?! recruiter| lead)|tecnologia|software"
            r"|(?<!treinamento e )desenvolvimento(?! de (?:pessoas|negocios|fornecedores)| humano"
            r"| organizacional| pessoal)|desenvolvedor[a]?|(?<!business )dev(?!\.? de negocios)"
            r"|developer|programacao|programador[a]?|(?<!protecao de )(?<!cadastro de )dados"
            r"|data(?! de )|sistemas?(?! (?:hidraulicos?|eletricos?|de gestao da qualidade)\b)"
            r"|computacao|informatica|(?<!obras e )infra(?:estrutura)?(?! urbana| viaria)"
            r"|redes(?! sociais)|seguranca da informacao|cyber\w*|cloud|devops"
            r"|machine learning|inteligencia artificial|ia|front[- ]?end|back[- ]?end"
            r"|full[- ]?stack|qa|testes?(?! clinicos| de materiais| laboratoriais)"
            r"|suporte (?:tecnico|de ti|em ti|ti|n[12]|de sistemas|a usuarios?|ao usuario)"
            r"|help[- ]?desk|banco de dados|sql|python|java(?:script)?|web(?! writer| designer)"
            r"|mobile|analytics|bi(?!-)|business intelligence|produto|ux|ui"
            r"|automacao(?! industrial| predial)|rpa|(?<!midia )(?<!publicidade )(?<!conteudo )"
            r"(?<!marketing )(?<!banco )(?<!educacao )(?<!direito )digital|inovacao"
            r"|engenharia de software"
            r"|ciencia da computacao|sistemas de informacao|ciencia de dados|analise de sistemas"
        ),
        exclusao=(
            r"(?<!pra )(?<!para )ti|t\.i\.?|tecnologia|informatica|desenvolvedor[a]?|developer"
            r"|programacao"
            r"|programador[a]?"
            r"|engenharia de software|ciencia da computacao|sistemas de informacao"
            r"|analise de sistemas|desenvolvimento de (?:software|sistemas|aplicacoes)"
            r"|software|android|ios|front[- ]?end|back[- ]?end|full[- ]?stack|devops|cyber\w*"
            r"|(?:banco|base) de dados|seguranca da informacao|help[- ]?desk"
        ),
        descricao=(
            r"tecnologia da informacao|ciencia da computacao|engenharia de software"
            r"|engenharia da computacao|sistemas de informacao"
            r"|analise e desenvolvimento de sistemas"
            r"|ciencia de dados|analise de dados|engenharia de dados|banco de dados"
            r"|desenvolvimento de (?:software|sistemas|aplicacoes|aplicativos|web)|programacao"
            r"|programador[a]?|desenvolvedor[a]?|linguagem de programacao|python|java(?:script)?"
            r"|sql|suporte tecnico|help-? ?desk|infraestrutura de ti|redes de computadores"
            r"|seguranca da informacao|machine learning|inteligencia artificial|power bi|devops"
            r"|cloud|front-?end|back-?end|full-?stack"
        ),
        termos_de_busca=(
            "desenvolvimento",
            "software",
            "TI",
            "dados",
            "sistemas",
            "programação",
            "computação",
            "informática",
            "tecnologia",
        ),
        subareas=(
            ("desenvolvimento_web", "Desenvolvimento web"),
            ("desenvolvimento_mobile", "Desenvolvimento mobile"),
            ("dados_ia", "Dados e IA"),
            ("infraestrutura_redes", "Infraestrutura e redes"),
            ("seguranca", "Segurança da informação"),
            ("suporte_tecnico", "Suporte técnico"),
            ("qa_testes", "QA e testes"),
        ),
        cursos_intercambiaveis=True,
    ),
    Area(
        nome="direito",
        cursos_sugeridos=("Direito",),
        habilidades=(
            "Redação",
            "Pesquisa jurídica",
            "Pacote Office",
            "Inglês",
            "Processo civil",
            "Direito do trabalho",
            "Contratos",
            "LGPD",
            "Atendimento",
            "Organização",
        ),
        cursos=("direito",),
        titulo=(
            JURIDICO_FORA_DE_PESSOA_JURIDICA + r"s?|direito|advocacia|contencioso|societario"
            r"|compliance|trabalhista|legal|cartorio|lgpd|tributari[ao]"
        ),
        exclusao=JURIDICO_FORA_DE_PESSOA_JURIDICA + r"s?|direito|compliance",
        descricao=(
            r"direito|"
            + JURIDICO_FORA_DE_PESSOA_JURIDICA
            + r"|advocacia|contencioso|peticao|escritorio de advocacia"
        ),
        termos_de_busca=("direito", "jurídico", "advocacia"),
        subareas=(
            ("direito_contencioso", "Contencioso"),
            ("direito_societario", "Societário e contratos"),
            ("direito_trabalhista", "Trabalhista"),
            ("compliance", "Compliance"),
        ),
    ),
    Area(
        nome="administracao",
        cursos_sugeridos=(
            "Administração",
            "Administração Pública",
            "Processos Gerenciais",
            "Secretariado Executivo",
        ),
        habilidades=(
            "Excel",
            "Pacote Office",
            "Comunicação",
            "Organização",
            "Atendimento ao cliente",
            "Gestão de projetos",
            "Power BI",
            "Inglês",
            "Redação",
            "Planejamento",
        ),
        cursos=(
            "administracao",
            "administracao de empresas",
            "administracao publica",
            "gestao",
            "gestao publica",
            "gestao empresarial",
            "processos gerenciais",
            "secretariado",
            "secretariado executivo",
        ),
        titulo=(
            r"administrativ[ao]|administracao|back[- ]?office|processos administrativos"
            r"|gestao(?! de (?:pessoas|trafego|redes sociais|marketing|conteudo)\b)|planejamento"
            r"|pmo|secretariado|processos gerenciais|projetos|processos e qualidade"
        ),
        exclusao=(
            r"back[- ]?office|processos administrativos|administrativ[ao]"
            r"|administracao(?! de (?:banco de dados|bancos de dados|redes|sistemas"
            r"|servidores|ti)\b)"
        ),
        descricao=(
            r"rotinas administrativas|processos administrativos|area administrativa"
            r"|apoio administrativo|suporte administrativo|assistente administrativ[ao]"
            r"|administracao de empresas"
        ),
        termos_de_busca=("administração", "administrativo", "gestão"),
        subareas=(
            ("rotinas_administrativas", "Rotinas administrativas"),
            ("gestao_de_projetos", "Gestão de projetos"),
            ("processos_e_qualidade", "Processos e qualidade"),
        ),
    ),
    Area(
        nome="financas",
        cursos_sugeridos=(
            "Ciências Contábeis",
            "Ciências Econômicas",
            "Gestão Financeira",
            "Ciências Atuariais",
        ),
        habilidades=(
            "Excel",
            "Power BI",
            "Contabilidade",
            "Matemática financeira",
            "SAP",
            "Inglês",
            "Análise de dados",
            "Fluxo de caixa",
            "Conciliação bancária",
            "Pacote Office",
        ),
        cursos=(
            "economia",
            "ciencias economicas",
            "ciencias contabeis",
            "contabilidade",
            "atuaria",
            "ciencias atuariais",
            "financas",
            "gestao financeira",
        ),
        titulo=(
            r"financeir[ao]|financas|contabil|contabilidade|fiscal|controladoria|tesouraria"
            r"|atuari\w*|auditoria|economi\w*|credito|cobranca|faturamento"
            r"|contas a (?:pagar|receber)|investimentos?|mercado de capitais|tributari[ao]"
            r"|compliance"
        ),
        exclusao=(
            r"financeir[ao]|contabil|contabilidade|atuari\w*|auditoria|financas"
            r"|economi\w*"
        ),
        descricao=(
            r"(?<!auxilio )(?<!apoio )(?<!ajuda )financeir[ao]|contabil|contabilidade|fiscal"
            r"|controladoria|tesouraria|auditoria|economia|conciliacao bancaria|contas a pagar"
            r"|contas a receber"
        ),
        termos_de_busca=("financeiro", "contábil", "economia", "controladoria"),
        subareas=(
            ("financeiro", "Financeiro"),
            ("contabil_fiscal", "Contábil e fiscal"),
            ("controladoria_auditoria", "Controladoria e auditoria"),
            ("mercado_financeiro", "Mercado financeiro"),
        ),
    ),
    Area(
        nome="marketing",
        cursos_sugeridos=(
            "Marketing",
            "Publicidade e Propaganda",
            "Jornalismo",
            "Design Gráfico",
            "Comunicação Social",
        ),
        habilidades=(
            "Redes sociais",
            "Canva",
            "Copywriting",
            "Redação",
            "Photoshop",
            "Google Analytics",
            "Meta Ads",
            "Produção de conteúdo",
            "Comunicação",
            "Inglês",
        ),
        cursos=(
            "marketing",
            "publicidade",
            "propaganda",
            "publicidade e propaganda",
            "jornalismo",
            "comunicacao",
            "comunicacao social",
            "design",
            "design grafico",
            "relacoes publicas",
            "marketing digital",
            "gestao de marketing",
        ),
        titulo=(
            r"marketing|endomarketing|comunicacao|imprensa|midias? sociais|redes sociais"
            r"|social media|publicidade|propaganda|conteudo|branding|crm|inteligencia de mercado"
            r"|design(?! de interiores| de processos)|jornalismo|relacoes publicas|e-?commerce"
            r"|audiovisual|editorial"
        ),
        exclusao=(
            r"marketing|endomarketing|comunicacao|imprensa|crm|inteligencia de mercado"
            r"|midias? sociais|redes sociais|social media|publicidade"
        ),
        descricao=(
            r"marketing|midias? sociais|redes sociais|publicidade|propaganda|producao de conteudo"
            r"|branding|assessoria de imprensa|social media"
            r"|comunicacao (?:institucional|interna|corporativa|social|integrada|visual)"
        ),
        termos_de_busca=("marketing", "comunicação", "publicidade"),
        subareas=(
            ("marketing_digital", "Marketing digital"),
            ("conteudo_e_redes", "Conteúdo e redes sociais"),
            ("comunicacao_institucional", "Comunicação institucional"),
            ("design_grafico", "Design gráfico"),
        ),
    ),
    Area(
        nome="pessoas",
        cursos_sugeridos=(
            "Psicologia",
            "Gestão de Recursos Humanos",
            "Gestão de Pessoas",
        ),
        habilidades=(
            "Recrutamento",
            "Entrevistas",
            "Comunicação",
            "Excel",
            "Pacote Office",
            "Organização",
            "Folha de pagamento",
            "LinkedIn",
            "Treinamento",
            "Inglês",
        ),
        cursos=(
            "psicologia",
            "recursos humanos",
            "gestao de pessoas",
            "gestao de recursos humanos",
        ),
        titulo=(
            r"recursos humanos|rh|recrutamento(?: e selecao)?|r&s|people|departamento pessoal"
            r"|treinamento e desenvolvimento|psicologia|gestao de pessoas"
            r"|desenvolvimento de pessoas|beneficios|cultura e clima|ponto eletronico"
        ),
        exclusao=(
            r"recursos humanos|rh|recrutamento e selecao|r&s|people|psicologia"
            r"|treinamento e desenvolvimento|gestao de pessoas"
        ),
        descricao=(
            r"recursos humanos|recrutamento e selecao|departamento pessoal|gestao de pessoas"
            r"|treinamento e desenvolvimento|psicologia"
        ),
        termos_de_busca=("recrutamento", "psicologia", "rh"),
        subareas=(
            ("recrutamento_e_selecao", "Recrutamento e seleção"),
            ("departamento_pessoal", "Departamento pessoal"),
            ("treinamento_e_desenvolvimento", "Treinamento e desenvolvimento"),
        ),
    ),
    Area(
        nome="comercial",
        cursos_sugeridos=(
            "Comércio Exterior",
            "Relações Internacionais",
            "Gestão Comercial",
        ),
        habilidades=(
            "Vendas",
            "Negociação",
            "Atendimento ao cliente",
            "CRM",
            "Prospecção",
            "Comunicação",
            "Excel",
            "Inglês",
            "Apresentações",
            "Organização",
        ),
        cursos=(
            "comercio exterior",
            "relacoes internacionais",
            "negocios",
            "negocios internacionais",
            "gestao comercial",
        ),
        titulo=(
            r"comercial|vendas|pre-?vendas?|inside sales|trade|comercio exterior|exportacao"
            r"|importacao|relacionamento com o cliente|atendimento ao cliente|customer success"
            r"|sdr|relacoes internacionais|e-?commerce|comercio eletronico"
        ),
        exclusao=r"comercial|vendas|pre-?vendas?|comercio exterior",
        descricao=(
            r"area comercial|equipe comercial|setor comercial|departamento comercial|vendas"
            r"|prospeccao|comercio exterior|atendimento ao cliente|carteira de clientes"
        ),
        termos_de_busca=("comercial", "vendas", "exportação", "importação"),
        subareas=(
            ("vendas", "Vendas"),
            ("atendimento_ao_cliente", "Atendimento ao cliente"),
            ("comercio_exterior", "Comércio exterior"),
        ),
    ),
    Area(
        nome="logistica",
        cursos_sugeridos=(
            "Logística",
            "Gestão de Logística",
            "Transportes",
        ),
        habilidades=(
            "Excel",
            "Controle de estoque",
            "SAP",
            "Compras",
            "Organização",
            "Planejamento",
            "Power BI",
            "Negociação",
            "Pacote Office",
            "Transportes",
        ),
        cursos=("logistica", "transportes", "gestao de logistica"),
        titulo=(
            r"logistic[ao]|suprimentos|supply|compras|estoque|almoxarifado|transportes?"
            r"|expedicao|distribuicao|armazem|pcp|frota"
        ),
        exclusao=r"logistic[ao]",
        descricao=r"logistica|suprimentos|supply chain|compras|controle de estoque|almoxarifado",
        termos_de_busca=("logística", "suprimentos", "compras"),
        subareas=(
            ("suprimentos_e_compras", "Suprimentos e compras"),
            ("estoque_e_armazem", "Estoque e armazém"),
            ("transporte_e_distribuicao", "Transporte e distribuição"),
        ),
    ),
    Area(
        nome="engenharias",
        cursos_sugeridos=(
            "Engenharia Civil",
            "Engenharia de Produção",
            "Engenharia Mecânica",
            "Engenharia Elétrica",
            "Arquitetura e Urbanismo",
        ),
        habilidades=(
            "AutoCAD",
            "Excel",
            "SolidWorks",
            "Revit",
            "MATLAB",
            "Desenho técnico",
            "Projetos",
            "Manutenção",
            "Segurança do trabalho",
            "Inglês",
        ),
        cursos=(
            "engenharia civil",
            "engenharia mecanica",
            "engenharia eletrica",
            "engenharia quimica",
            "engenharia ambiental",
            "engenharia de producao",
            "arquitetura",
            "arquitetura e urbanismo",
            "engenharia de controle e automacao",
            "engenharia mecatronica",
            "engenharia eletronica",
            "engenharia de telecomunicacoes",
            "engenharia de materiais",
            "engenharia de petroleo",
            "engenharia de alimentos",
            "engenharia de seguranca do trabalho",
            "engenharia ambiental e sanitaria",
        ),
        titulo=(
            r"engenharia(?! de software| da computacao| de computacao| de dados| de sistemas)"
            r"|eletronic[ao]|eletrotecnic[ao]|eletric[ao]|mecanic[ao]|mecatronic[ao]|civil"
            r"|quimic[ao]|ambiental|manufatura|producao(?! de conteudo| audiovisual| editorial"
            r"| de material| de eventos| (?:de )?videos?)|manutencao|obras|arquitetura"
            r"|design de interiores"
            r"|embalagens|seguranca do trabalho|automacao industrial|telecomunicacoes"
        ),
        exclusao=(
            r"eletronic[ao](?! eletronico)|eletrotecnic[ao]|mecanic[ao]|(?<!direito )(?<!processo )"
            r"(?<!registro )(?<!responsabilidade )civil|quimic[ao]|(?<!direito )(?<!educacao )"
            r"ambiental|manufatura"
            r"|producao(?! de conteudo| audiovisual| editorial| de material| de eventos"
            r"| (?:de )?videos?)"
            r"|arquitetura(?! de (?:software|sistemas|solucoes|dados|redes"
            r"|informacao|ti)\b)|design de interiores|embalagens"
        ),
        descricao=(
            r"engenharia (?:civil|mecanica|eletrica|quimica|ambiental|de producao)|manufatura"
            r"|autocad|obras|manutencao industrial|seguranca do trabalho"
        ),
        termos_de_busca=("engenharia", "produção", "manutenção"),
        subareas=(
            ("engenharia_civil", "Engenharia civil"),
            ("engenharia_mecanica", "Engenharia mecânica"),
            ("engenharia_eletrica", "Engenharia elétrica"),
            ("engenharia_de_producao", "Engenharia de produção"),
            ("meio_ambiente_e_seguranca", "Meio ambiente e segurança"),
        ),
    ),
    Area(
        nome="saude",
        cursos_sugeridos=(
            "Enfermagem",
            "Fisioterapia",
            "Nutrição",
            "Farmácia",
            "Educação Física",
        ),
        habilidades=(
            "Atendimento ao paciente",
            "Biossegurança",
            "Primeiros socorros",
            "Prontuário",
            "Comunicação",
            "Organização",
            "Pacote Office",
            "Anatomia",
            "Laboratório",
            "Inglês",
        ),
        cursos=(
            "medicina",
            "enfermagem",
            "fisioterapia",
            "nutricao",
            "farmacia",
            "biomedicina",
            "odontologia",
            "educacao fisica",
            "biologia",
            "fonoaudiologia",
            "terapia ocupacional",
            "ciencias biologicas",
        ),
        titulo=(
            r"fisioterapia|enfermagem|nutricao|farmacia|biomedicina|odontologia|laboratorio"
            r"|clinic[ao]|hospitalar|saude|educacao fisica|fonoaudiologia|biologia"
            r"|terapia ocupacional|medicina"
        ),
        exclusao=r"fisioterapia|enfermagem|nutricao|farmacia",
        descricao=r"enfermagem|fisioterapia|nutricao|farmacia|laboratorio|area da saude|clinica",
        termos_de_busca=("saúde", "enfermagem", "laboratório"),
        subareas=(
            ("assistencia_a_saude", "Assistência à saúde"),
            ("laboratorio_e_pesquisa", "Laboratório e pesquisa"),
            ("saude_publica", "Saúde pública"),
        ),
    ),
    Area(
        nome="educacao",
        cursos_sugeridos=(
            "Pedagogia",
            "Letras",
            "História",
            "Geografia",
        ),
        habilidades=(
            "Didática",
            "Comunicação",
            "Planejamento de aulas",
            "Produção de material",
            "Pacote Office",
            "Redação",
            "Organização",
            "Inglês",
            "Canva",
            "Educação inclusiva",
        ),
        cursos=("pedagogia", "letras", "historia", "geografia", "licenciatura"),
        titulo=(
            r"pedagogia|docencia|professor[a]?|monitoria|educacional|educacao(?! fisica)|escola"
            r"|ensino(?! medio)|sala de aula|pedagogic[ao]|letras|historia|geografia"
            r"|material didatico"
        ),
        exclusao=r"pedagogia",
        descricao=r"pedagogia|docencia|acompanhamento pedagogico|material didatico",
        termos_de_busca=("pedagogia", "educação", "ensino"),
        subareas=(
            ("docencia_e_monitoria", "Docência e monitoria"),
            ("coordenacao_pedagogica", "Coordenação pedagógica"),
            ("producao_de_material", "Produção de material didático"),
        ),
    ),
    Area(
        nome="turismo",
        cursos_sugeridos=(
            "Turismo",
            "Hotelaria",
            "Gastronomia",
            "Eventos",
        ),
        habilidades=(
            "Atendimento ao cliente",
            "Inglês",
            "Espanhol",
            "Organização de eventos",
            "Comunicação",
            "Excel",
            "Reservas",
            "Hospitalidade",
            "Cozinha",
            "Vendas",
        ),
        cursos=("turismo", "hotelaria", "gastronomia", "eventos"),
        titulo=(
            r"turismo|hotelaria|gastronomia|eventos|hospitalidade|agencia de viagens|hotel"
            r"|cozinha|restaurante"
        ),
        exclusao=r"turismo|hotelaria|gastronomia",
        descricao=r"turismo|hotelaria|gastronomia|organizacao de eventos",
        termos_de_busca=("turismo", "hotelaria", "eventos"),
        subareas=(
            ("eventos", "Eventos"),
            ("hotelaria", "Hotelaria"),
            ("gastronomia", "Gastronomia"),
        ),
    ),
)


TRAVESSOES = str.maketrans(
    {"\u2010": "-", "\u2011": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-"}
)


def normalizar(texto: str) -> str:
    com_hifen = texto.translate(TRAVESSOES)
    sem_acentos = unicodedata.normalize("NFKD", com_hifen).encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acentos.casefold().split())


HABILIDADES_GERAIS = (
    "Excel",
    "Pacote Office",
    "Inglês",
    "Comunicação",
    "Redação",
    "Organização",
    "Atendimento ao cliente",
    "Power BI",
    "Canva",
    "Planejamento",
)
AREAS_POR_NOME = {area.nome: area for area in AREAS}
SUBAREAS = tuple(valor for area in AREAS for valor, _ in area.subareas)
ROTULOS_DAS_SUBAREAS = {valor: rotulo for area in AREAS for valor, rotulo in area.subareas}
AREA_DA_SUBAREA = {valor: area.nome for area in AREAS for valor, _ in area.subareas}
PADROES_DE_TITULO = {
    area.nome: re.compile(
        r"\b(?:"
        + "|".join(
            [area.titulo]
            + [re.escape(nome) for nome in area.cursos]
            + [re.escape(normalizar(rotulo)) for _, rotulo in area.subareas]
        )
        + r")\b"
    )
    for area in AREAS
}
PADROES_DE_EXCLUSAO = {area.nome: re.compile(rf"\b(?:{area.exclusao})\b") for area in AREAS}
PADROES_DE_DESCRICAO = {area.nome: re.compile(rf"\b(?:{area.descricao})\b") for area in AREAS}
CONTEXTO_DE_FORMACAO = (
    r"cursando|cursar|estudantes?|graduand[oa]s?|graduacao|formacao|formad[oa]s?|bacharelado"
    r"|bacharel|licenciatura|tecnologo|ensino superior|nivel superior|superior (?:em|de|completo)"
    r"|cursos?(?=\s*:|\s+(?:de|em|aceitos|desejados|relacionados|superior))|aceita(?:mos|m)?"
    r"|vagas? para|areas? (?:de|da|do)"
)
CONTEXTO_DE_ATUACAO = (
    rf"{CONTEXTO_DE_FORMACAO}|setor (?:de|da|do)|departamento (?:de|da|do)|equipe (?:de|da|do)"
    r"|time (?:de|da|do)|atuar|atuara|atuacao|atividades|responsabilidades|rotinas? (?:de|da|do)"
    r"|apoio|apoiar|auxiliar|suporte|conhecimentos? (?:em|de)|experiencia (?:em|com)|desejavel"
    r"|requisitos?|vivencia|interesse (?:em|por)|habilidades? (?:em|com)|dominio (?:de|em)"
    r"|nocoes (?:de|em)|elaborar|elaboracao"
)
ROTULO_DE_FORMACAO = (
    r"(?:curso(?:s|\(s\))?|formacao|graduacao|escolaridade|cursando|(?:ensino|nivel) superior)"
    r"(?:[\s*]+(?:aceit[oa]s|academica|desejad[oa]s?|desejave(?:l|is)|necessari[oa]s?|em|de"
    r"|andamento|curso|abaixo)){0,2}"
)
PALAVRAS_ATE_O_TERMO = 24
JANELA_DE_CONTEXTO = 260
FIM_DE_FRASE = ". "


def _padrao_de_contexto(alternativas: str) -> re.Pattern[str]:
    return re.compile(
        rf"\b(?:{alternativas})\b:?(?:[^:\w]+\w+){{0,{PALAVRAS_ATE_O_TERMO}}}?[^:\w]*$"
    )


PADRAO_CONTEXTO_DE_FORMACAO = _padrao_de_contexto(CONTEXTO_DE_FORMACAO)
PADRAO_CONTEXTO_DE_ATUACAO = _padrao_de_contexto(CONTEXTO_DE_ATUACAO)
PADRAO_ROTULO_DE_FORMACAO = re.compile(
    rf"\b{ROTULO_DE_FORMACAO}[\s*]*:"
    rf"(?:[^:\w]*\w+(?:[^:\w]+\w+){{0,{PALAVRAS_ATE_O_TERMO - 1}}}?)?[^:\w]*$"
)


def precedido_de_contexto_de_formacao(texto: str, posicao: int) -> bool:
    return _precedido_de(PADRAO_CONTEXTO_DE_FORMACAO, texto, posicao) or _precedido_de(
        PADRAO_ROTULO_DE_FORMACAO, texto, posicao
    )


def precedido_de_contexto_de_atuacao(texto: str, posicao: int) -> bool:
    return _precedido_de(PADRAO_CONTEXTO_DE_ATUACAO, texto, posicao)


def _precedido_de(padrao: re.Pattern[str], texto: str, posicao: int) -> bool:
    inicio = max(0, posicao - JANELA_DE_CONTEXTO, texto.rfind(FIM_DE_FRASE, 0, posicao))
    return padrao.search(texto[inicio:posicao]) is not None


PREFIXOS_DE_FORMACAO = (
    "curso superior de tecnologia",
    "curso superior",
    "ensino superior",
    "nivel superior",
    "bacharelado",
    "licenciatura",
    "tecnologo",
    "tecnologia",
    "tecnico",
    "graduacao",
    "graduando",
    "graduanda",
    "superior",
    "cursando",
    "estudante",
    "estudantes",
    "formacao",
    "formado",
    "formada",
    "bacharel",
    "aluno",
    "aluna",
    "alunos",
    "cursos",
    "curso",
)
CONECTORES_DE_FORMACAO = ("em", "de", "do", "da", "no", "na")
SUFIXOS_DE_FORMACAO = (
    "em andamento",
    "em curso",
    "incompleto",
    "completo",
    "concluido",
    "cursando",
)
TERMOS_GENERICOS_DE_FORMACAO = (
    "ensino superior",
    "nivel superior",
    "curso superior",
    "superior",
    "graduacao",
    "qualquer curso",
    "qualquer graduacao",
    "qualquer formacao",
    "todos os cursos",
    "areas afins",
    "areas correlatas",
)
SINONIMOS_DE_CURSO = {
    "ti": "tecnologia da informacao",
    "rh": "recursos humanos",
    "ciencias economicas": "economia",
    "ciencias juridicas": "direito",
    "ciencias juridicas e sociais": "direito",
    "ciencias contabeis": "contabilidade",
    "ciencias atuariais": "atuaria",
    "gestao de recursos humanos": "recursos humanos",
    "administracao de empresas": "administracao",
    "adm": "administracao",
    "publicidade e propaganda": "publicidade",
    "propaganda": "publicidade",
    "ciencias da computacao": "ciencia da computacao",
    "ads": "analise e desenvolvimento de sistemas",
    "comunicacao social": "comunicacao",
    "engenharia da computacao": "engenharia de computacao",
    "t.i": "tecnologia da informacao",
    "t.i.": "tecnologia da informacao",
    "processamento de dados": "tecnologia da informacao",
    "sistemas da informacao": "sistemas de informacao",
    "sistema da informacao": "sistemas de informacao",
    "sistema de informacao": "sistemas de informacao",
    "si": "sistemas de informacao",
    "redes": "redes de computadores",
    "data science": "ciencia de dados",
    "gestao da ti": "gestao da tecnologia da informacao",
    "gestao de ti": "gestao da tecnologia da informacao",
    "gestao de rh": "recursos humanos",
    "tecnologia": "tecnologia da informacao",
    "ciberseguranca": "seguranca cibernetica",
    "sistemas para a internet": "sistemas para internet",
    "desenvolvimento de software": "desenvolvimento de sistemas",
    "rede de computadores": "redes de computadores",
    "analise de sistema": "analise de sistemas",
}
ABREVIACOES_DE_FORMACAO = {
    "eng": "engenharia",
    "adm": "administracao",
    "cienc": "ciencias",
    "cien": "ciencias",
    "c": "ciencias",
}
CURSOS_CONHECIDOS = frozenset(nome for area in AREAS for nome in area.cursos)
_UM_PREFIXO_DE_FORMACAO = re.compile(
    rf"^(?:{'|'.join(PREFIXOS_DE_FORMACAO)})(?: (?:{'|'.join(CONECTORES_DE_FORMACAO)}))?\s+"
)
_SUFIXO_DE_FORMACAO = re.compile(rf"(?:\s*[-–|:]\s*|\s+)(?:{'|'.join(SUFIXOS_DE_FORMACAO)})$")
_ABREVIACAO_NO_INICIO = re.compile(rf"^({'|'.join(ABREVIACOES_DE_FORMACAO)})(?:\.\s*|\s+)(?=[a-z])")


_PONTUACAO_NO_INICIO = re.compile(r"^[^a-z0-9]+")
_PONTUACAO_NO_FIM = re.compile(r"[^a-z0-9]+$")
_COMPLEMENTO_DO_NOME = re.compile(r"\s*(?:\(|[-–|/,]).*$")


def normalizar_curso(curso: str) -> str:
    sem_complemento = _COMPLEMENTO_DO_NOME.sub("", _PONTUACAO_NO_INICIO.sub("", normalizar(curso)))
    texto = _SUFIXO_DE_FORMACAO.sub("", _PONTUACAO_NO_FIM.sub("", sem_complemento))
    while True:
        if texto in TERMOS_GENERICOS_DE_FORMACAO:
            return ""
        if texto in SINONIMOS_DE_CURSO:
            return SINONIMOS_DE_CURSO[texto]
        if texto in CURSOS_CONHECIDOS:
            return texto
        abreviacao = _ABREVIACAO_NO_INICIO.match(texto)
        if abreviacao is not None:
            expansao = ABREVIACOES_DE_FORMACAO[abreviacao.group(1)]
            texto = f"{expansao} {texto[abreviacao.end() :]}"
            continue
        prefixo = _UM_PREFIXO_DE_FORMACAO.match(texto)
        if prefixo is None:
            return texto
        texto = texto[prefixo.end() :]


def nomes_do_curso(curso: str) -> tuple[str, ...]:
    normalizado = normalizar_curso(curso)
    if not normalizado:
        return ()
    compostos = tuple(
        sinonimo
        for sinonimo, alvo in SINONIMOS_DE_CURSO.items()
        if alvo == normalizado and " " in sinonimo
    )
    return (normalizado, *compostos)


PADRAO_CURSO_TECNICO = re.compile(
    r"^(?:(?:cursando|estudantes?|alun[oa]s?|curso|ensino|medio|nivel|formacao)(?: d[eoa])?\s+)*"
    r"tecnic[oa]s?\b"
)
PADRAO_ENSINO_MEDIO = re.compile(r"^(?:cursando\s+)?(?:ensino|nivel) medio\b")
PADRAO_NIVEL_SUPERIOR_POR_EXTENSO = re.compile(
    r"\b(?:superior|graduacao|graduand[oa]s?|bacharel(?:ado)?|licenciatura|tecnolog[oa]s?"
    r"|faculdade|universitari[oa]s?)\b"
)
PADRAO_NIVEL_SUPERIOR = re.compile(rf"{PADRAO_NIVEL_SUPERIOR_POR_EXTENSO.pattern}|\b(?:cst|ads)\b")


def curso_de_nivel_tecnico(curso: str) -> bool:
    texto = normalizar(curso)
    return (
        PADRAO_CURSO_TECNICO.match(texto) is not None
        and PADRAO_NIVEL_SUPERIOR.search(texto) is None
    )


def formacao_de_nivel_superior(curso: str) -> bool:
    texto = normalizar(curso)
    if curso_de_nivel_tecnico(curso) or PADRAO_ENSINO_MEDIO.match(texto):
        return False
    return bool(normalizar_curso(curso)) or PADRAO_NIVEL_SUPERIOR.search(texto) is not None


DURACAO_PADRAO_EM_SEMESTRES = {
    **dict.fromkeys(
        (
            "administracao",
            "administracao de empresas",
            "administracao publica",
            "ciencia da computacao",
            "sistemas de informacao",
            "sistema de informacao",
            "ciencias contabeis",
            "contabilidade",
            "economia",
            "ciencias economicas",
            "ciencias atuariais",
            "atuaria",
            "jornalismo",
            "publicidade e propaganda",
            "relacoes publicas",
            "relacoes internacionais",
            "pedagogia",
            "nutricao",
            "biomedicina",
        ),
        8,
    ),
    **dict.fromkeys(
        (
            "direito",
            "psicologia",
            "arquitetura",
            "arquitetura e urbanismo",
            "enfermagem",
            "fisioterapia",
            "farmacia",
            "odontologia",
            "engenharia da computacao",
            "engenharia de computacao",
            "engenharia civil",
            "engenharia mecanica",
            "engenharia eletrica",
            "engenharia quimica",
            "engenharia ambiental",
            "engenharia de producao",
            "engenharia de controle e automacao",
            "engenharia mecatronica",
            "engenharia eletronica",
            "engenharia de telecomunicacoes",
            "engenharia de materiais",
            "engenharia de petroleo",
            "engenharia de alimentos",
            "engenharia ambiental e sanitaria",
        ),
        10,
    ),
    "medicina": 12,
}
SEMESTRES_DOS_CURSOS = {
    normalizar_curso(nome): semestres for nome, semestres in DURACAO_PADRAO_EM_SEMESTRES.items()
}
PADRAO_CURSO_DE_TECNOLOGO = re.compile(
    r"\b(?:tecnolog[oa]s?|cst)\b|^(?:curso superior de )?tecnologia em\b"
)


def semestres_do_curso(curso: str) -> int | None:
    if curso_de_nivel_tecnico(curso) or PADRAO_CURSO_DE_TECNOLOGO.search(normalizar(curso)):
        return None
    return SEMESTRES_DOS_CURSOS.get(normalizar_curso(curso))


def area_do_curso(curso: str) -> str | None:
    normalizado = normalizar_curso(curso)
    candidatas = [
        (len(nome), area.nome) for area in AREAS for nome in area.cursos if nome == normalizado
    ]
    if candidatas:
        return max(candidatas)[1]
    if normalizado and normalizar(curso).startswith("licenciatura"):
        return "educacao"
    return None


def titulo_e_da_area(titulo: str, area: str | None) -> bool:
    padrao = PADROES_DE_TITULO.get(area or "")
    return padrao is not None and padrao.search(titulo) is not None


def descricao_e_da_area(descricao: str, area: str | None) -> bool:
    padrao = PADROES_DE_DESCRICAO.get(area or "")
    if padrao is None:
        return False
    return any(
        precedido_de_contexto_de_atuacao(descricao, ocorrencia.start())
        for ocorrencia in padrao.finditer(descricao)
    )


def titulo_e_de_outra_area(titulo: str, area: str | None) -> bool:
    return any(
        nome != area and padrao.search(titulo) is not None
        for nome, padrao in PADROES_DE_EXCLUSAO.items()
    )


def termos_de_busca(areas: set[str]) -> tuple[str, ...]:
    escolhidas = [area for area in AREAS if area.nome in areas]
    return tuple(termo for area in escolhidas for termo in area.termos_de_busca)


def subareas_do_curso(curso: str) -> tuple[tuple[str, str], ...]:
    area = area_do_curso(curso)
    return AREAS_POR_NOME[area].subareas if area else ()


def catalogo_do_site() -> dict:
    return {
        "areas": [
            {
                "nome": area.nome,
                "cursos": list(area.cursos),
                "subareas": [{"valor": valor, "rotulo": rotulo} for valor, rotulo in area.subareas],
                "habilidades": list(area.habilidades),
                "cursos_sugeridos": list(area.cursos_sugeridos),
            }
            for area in AREAS
        ],
        "habilidades_gerais": list(HABILIDADES_GERAIS),
        "prefixos": list(PREFIXOS_DE_FORMACAO),
        "conectores": list(CONECTORES_DE_FORMACAO),
        "sufixos": list(SUFIXOS_DE_FORMACAO),
        "genericos": list(TERMOS_GENERICOS_DE_FORMACAO),
        "sinonimos": dict(SINONIMOS_DE_CURSO),
        "abreviacoes": dict(ABREVIACOES_DE_FORMACAO),
    }
