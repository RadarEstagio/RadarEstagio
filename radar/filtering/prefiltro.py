import re

from radar.domain.areas import (
    PADRAO_NIVEL_SUPERIOR_POR_EXTENSO,
    area_do_curso,
    curso_de_nivel_tecnico,
    descricao_e_da_area,
    nomes_do_curso,
    normalizar,
    precedido_de_contexto_de_formacao,
    titulo_e_da_area,
    titulo_e_de_outra_area,
)
from radar.domain.models import Modalidade, Perfil, Vaga
from radar.domain.publico import PublicoDaVaga, publico_da_vaga
from radar.domain.regioes import Proximidade, proximidade

PADRAO_ESTAGIO = re.compile(r"\bestagi|\bintern(?:ship)?s?\b")
PADRAO_SENIORIDADE = re.compile(r"\b(?:pleno|senior|especialista|coordenador)\b")
PADRAO_ENSINO_MEDIO = re.compile(
    r"\b(?:jovem|menor) aprendiz\b|\b(?:estudantes?|alunos?|para) (?:d[eo] )?ensino medio\b"
    r"|^\W*estagio\W+(?:de |em )?ensino medio\b|\bnivel medio\b"
)
PADRAO_ENSINO_TECNICO = re.compile(
    r"\b(?:vaga|estagio|estagiari[oa]s?|oportunidade)(?: de estagio)?\s+para\s+(?:(?:os|as)\s+)?"
    r"(?:estudantes?|alun[oa]s?)\s+(?:d[eoa]s?\s+)?"
    r"(?:(?:ensino|curso|nivel)\s+tecnico|tecnicos?)\b"
    r"|^\W*estagi\w*\W+(?:(?:de|para)\s+)?(?:curso|nivel) tecnico\b"
    r"|(?:^|\s[-|:]\s*)nivel tecnico\s*(?:$|[-|:(])"
)
PADRAO_TITULO_TAMBEM_SUPERIOR = re.compile(
    rf"{PADRAO_NIVEL_SUPERIOR_POR_EXTENSO.pattern}|\b(?:ou|e|em) (?:cst|ads)\b"
)
PADRAO_POS_GRADUACAO = re.compile(
    r"\b(?:mestrado|doutorado|mestrand[oa]s?|doutorand[oa]s?|pos-?graduacao|pos-?graduand[oa]s?)\b"
)
NIVEL_DE_GRADUACAO = (
    r"(?<!pos-)(?<!pos )\b(?:graduacao|graduand[oa]s?|universitari[oa]s?|superior)\b"
)
LIGACAO_ENTRE_NIVEIS = r"(?:\s*(?:,|/|\bou\b|\be\b)\s*)+"
PADRAO_GRADUACAO_JUNTO_DA_POS = re.compile(
    rf"{NIVEL_DE_GRADUACAO}{LIGACAO_ENTRE_NIVEIS}{PADRAO_POS_GRADUACAO.pattern}"
    rf"|{PADRAO_POS_GRADUACAO.pattern}{LIGACAO_ENTRE_NIVEIS}{NIVEL_DE_GRADUACAO}"
)
PADRAO_ANOS_DE_EXPERIENCIA = re.compile(
    r"(\d+)\s*\+?\s*anos?\s+de\s+experiencia"
    r"|experiencia\s+(?:minima\s+)?(?:de\s+)?(\d+)\s*\+?\s*anos?"
)
PADRAO_QUALQUER_FORMACAO = re.compile(
    r"\b(?:qualquer|todos os|todas as)\s+(?:cursos?|formacao|formacoes|graduacao|graduacoes)"
    r"\b(?!\s+(?:de|da|do|das|dos|em|na|no)\b)"
)
PADRAO_TRABALHO_REMOTO = re.compile(r"\b(?:remoto|remota|remote|home[\s-]*office|tele-?trabalho)\b")
PADRAO_TRABALHO_PRESENCIAL = re.compile(r"\b(?:presencial(?:mente)?|hibrid[oa]|hybrid|on-?site)\b")
PADRAO_EXPERIENCIA_DISPENSADA = re.compile(
    r"\bnao\s+(?:\w+\s+){0,3}?(?:exig\w*|ped\w*|precis\w*|requer\w*|necessari\w*)"
    r"|\bsem\s+(?:a\s+)?necessidade\b"
    r"|\bdispensa\w*\b"
)
ANOS_DE_EXPERIENCIA_QUE_DESCARTAM = range(2, 10)
DIGITOS_DE_UM_NUMERO_DE_ANOS = 4
PALAVRAS_ANTES_DA_EXIGENCIA = 8
PALAVRAS_DEPOIS_DA_EXIGENCIA = 4
PADRAO_FIM_DA_ORACAO = re.compile(r"[.,;](?:\s|$)")
PADRAO_PALAVRA = re.compile(r"[a-z0-9]+")
MINIMO_DE_PALAVRAS_ALEM_DO_TITULO = 10
EMPRESAS_NAO_IDENTIFICADAS = frozenset(
    {
        "",
        "empresa nao informada",
        "confidencial",
        "empresa confidencial",
        "empresa com nome confidencial",
    }
)


def nao_e_estagio(vaga: Vaga) -> bool:
    return PADRAO_ESTAGIO.search(normalizar(vaga.titulo)) is None


def empresa_nao_identificada(vaga: Vaga) -> bool:
    nome = " ".join(palavras(vaga.empresa))
    return nome in EMPRESAS_NAO_IDENTIFICADAS


def anuncio_sem_descricao(vaga: Vaga) -> bool:
    palavras_do_titulo = set(palavras(vaga.titulo))
    alem_do_titulo = [
        palavra for palavra in palavras(vaga.descricao) if palavra not in palavras_do_titulo
    ]
    return len(alem_do_titulo) < MINIMO_DE_PALAVRAS_ALEM_DO_TITULO


def palavras(texto: str) -> list[str]:
    return PADRAO_PALAVRA.findall(normalizar(texto))


def exige_senioridade(vaga: Vaga) -> bool:
    return PADRAO_SENIORIDADE.search(normalizar(vaga.titulo)) is not None


def exige_pos_graduacao(vaga: Vaga) -> bool:
    titulo = normalizar(vaga.titulo)
    if PADRAO_GRADUACAO_JUNTO_DA_POS.search(titulo):
        return False
    return PADRAO_POS_GRADUACAO.search(titulo) is not None


def exige_ensino_medio(vaga: Vaga) -> bool:
    titulo = normalizar(vaga.titulo)
    if PADRAO_TITULO_TAMBEM_SUPERIOR.search(titulo):
        return False
    return PADRAO_ENSINO_MEDIO.search(titulo) is not None


def exige_ensino_tecnico(vaga: Vaga, perfil: Perfil) -> bool:
    if curso_de_nivel_tecnico(perfil.curso):
        return False
    titulo = normalizar(vaga.titulo)
    if PADRAO_TITULO_TAMBEM_SUPERIOR.search(titulo):
        return False
    return PADRAO_ENSINO_TECNICO.search(titulo) is not None


def vaga_exclusiva_para_pcd(vaga: Vaga, perfil: Perfil) -> bool:
    if perfil.pessoa_com_deficiencia is not False:
        return False
    return publico_da_vaga(vaga) is PublicoDaVaga.EXCLUSIVO_PCD


def fora_da_area_do_curso(vaga: Vaga, perfil: Perfil) -> bool:
    area = area_do_curso(perfil.curso)
    titulo = normalizar(vaga.titulo)
    descricao = normalizar(vaga.descricao)
    if aceita_qualquer_formacao(descricao) or menciona_o_curso(descricao, perfil.curso):
        return False
    if area is None:
        return titulo_e_de_outra_area(titulo, None)
    if titulo_e_da_area(titulo, area):
        return False
    if titulo_e_de_outra_area(titulo, area):
        return True
    return not descricao_e_da_area(descricao, area)


def aceita_qualquer_formacao(descricao: str) -> bool:
    return PADRAO_QUALQUER_FORMACAO.search(descricao) is not None


def menciona_o_curso(descricao: str, curso_do_perfil: str) -> bool:
    return any(
        precedido_de_contexto_de_formacao(descricao, ocorrencia.start())
        for nome in nomes_do_curso(curso_do_perfil)
        for ocorrencia in re.finditer(rf"\b{re.escape(nome)}\b", descricao)
    )


def exige_anos_de_experiencia(vaga: Vaga) -> bool:
    texto = normalizar(f"{vaga.titulo} {vaga.descricao}")
    anos_exigidos = (
        int(grupo)
        for ocorrencia in PADRAO_ANOS_DE_EXPERIENCIA.finditer(texto)
        if not exigencia_negada(texto, ocorrencia.start(), ocorrencia.end())
        for grupo in ocorrencia.groups()
        if grupo and len(grupo) <= DIGITOS_DE_UM_NUMERO_DE_ANOS
    )
    return any(anos in ANOS_DE_EXPERIENCIA_QUE_DESCARTAM for anos in anos_exigidos)


def exigencia_negada(texto: str, inicio: int, fim: int) -> bool:
    inicio_da_frase = texto.rfind(". ", 0, inicio) + 1
    fim_da_oracao = PADRAO_FIM_DA_ORACAO.search(texto, fim)
    anteriores = texto[inicio_da_frase:inicio].split()[-PALAVRAS_ANTES_DA_EXIGENCIA:]
    seguintes = texto[fim : fim_da_oracao.start() if fim_da_oracao else len(texto)].split()
    return any(
        PADRAO_EXPERIENCIA_DISPENSADA.search(" ".join(palavras)) is not None
        for palavras in (anteriores, seguintes[:PALAVRAS_DEPOIS_DA_EXIGENCIA])
    )


def localizacao_incompativel(vaga: Vaga, perfil: Perfil) -> bool:
    alcancavel = proximidade(vaga.localizacao, perfil.cidade) is not Proximidade.DISTANTE
    if perfil.modalidade is Modalidade.PRESENCIAL:
        return not alcancavel
    return not alcancavel and not admite_remoto(vaga)


def admite_remoto(vaga: Vaga) -> bool:
    if vaga.modalidade is not None:
        return vaga.modalidade is Modalidade.REMOTO
    texto = normalizar(f"{vaga.titulo} {vaga.descricao}")
    return PADRAO_TRABALHO_REMOTO.search(texto) is not None


def modalidade_incompativel(vaga: Vaga, perfil: Perfil) -> bool:
    if perfil.modalidade is not Modalidade.REMOTO:
        return False
    if vaga.modalidade is not None:
        return vaga.modalidade is not Modalidade.REMOTO
    texto = normalizar(f"{vaga.titulo} {vaga.descricao}")
    exige_presenca = PADRAO_TRABALHO_PRESENCIAL.search(texto) is not None
    admite_remoto = PADRAO_TRABALHO_REMOTO.search(texto) is not None
    return exige_presenca and not admite_remoto


MOTIVOS_DE_DESCARTE = (
    ("nao_e_estagio", lambda vaga, perfil: nao_e_estagio(vaga)),
    ("empresa_nao_identificada", lambda vaga, perfil: empresa_nao_identificada(vaga)),
    ("anuncio_sem_descricao", lambda vaga, perfil: anuncio_sem_descricao(vaga)),
    ("exige_senioridade", lambda vaga, perfil: exige_senioridade(vaga)),
    ("exige_pos_graduacao", lambda vaga, perfil: exige_pos_graduacao(vaga)),
    ("exige_ensino_medio", lambda vaga, perfil: exige_ensino_medio(vaga)),
    ("exige_ensino_tecnico", exige_ensino_tecnico),
    ("exclusiva_para_pcd", vaga_exclusiva_para_pcd),
    ("fora_da_area_do_curso", fora_da_area_do_curso),
    ("exige_anos_de_experiencia", lambda vaga, perfil: exige_anos_de_experiencia(vaga)),
    ("localizacao_incompativel", localizacao_incompativel),
    ("modalidade_incompativel", modalidade_incompativel),
)


def motivo_do_descarte(vaga: Vaga, perfil: Perfil) -> str | None:
    for motivo, descarta in MOTIVOS_DE_DESCARTE:
        if descarta(vaga, perfil):
            return motivo
    return None


def deve_descartar(vaga: Vaga, perfil: Perfil) -> bool:
    return motivo_do_descarte(vaga, perfil) is not None


def filtrar(vagas: list[Vaga], perfil: Perfil) -> list[Vaga]:
    return [vaga for vaga in vagas if not deve_descartar(vaga, perfil)]
