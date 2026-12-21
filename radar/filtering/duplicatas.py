import re
from collections.abc import Callable

from radar.domain.models import Vaga
from radar.domain.regioes import Municipio, identificar_municipio
from radar.filtering.prefiltro import EMPRESAS_NAO_IDENTIFICADAS, normalizar

PADRAO_PALAVRA = re.compile(r"[a-z0-9]+(?:#|\+\+)?")
PADRAO_SUFIXO_DE_AGREGADOR = re.compile(r"\s*-\s*(?:vaga(?: aberta)?|recrutamento aberto)\s*$")
SIGLAS_DOS_ESTADOS = (
    "ac|al|ap|am|ba|ce|df|es|go|ma|mt|ms|mg|pa|pb|pr|pe|pi|rj|rn|rs|ro|rr|sc|sp|se|to"
)
PADRAO_SUFIXO_DE_ESTADO = re.compile(rf"(?:\s*[-–|/]\s*(?:{SIGLAS_DOS_ESTADOS}))+\s*$")
PALAVRAS_QUE_NAO_DISTINGUEM_O_TITULO = frozenset(
    {"estagio", "estagiario", "estagiaria", "estagiarios", "em", "de", "da", "do", "e", "vaga"}
)
MINIMO_DE_PALAVRAS_QUE_DISTINGUEM_O_TITULO = 2
PADRAO_NATUREZA_JURIDICA = re.compile(r"(?:\s+(?:ltda|llc|inc|eireli|me|epp|sa|s a|corp))+$")
SEMELHANCA_MINIMA_ENTRE_DESCRICOES = 0.8
MINIMO_DE_PALAVRAS_PARA_COMPARAR = 20
PALAVRAS_COMPARADAS_DA_DESCRICAO = 40
FONTES_QUE_SO_ENTREGAM_TRECHO = frozenset({"jooble"})
PADRAO_RETICENCIAS = re.compile(r"\.\.\.|…")
COBERTURA_MINIMA_DO_TRECHO = 1.0


def chave_de_duplicata(vaga: Vaga) -> tuple[str, str, Municipio, str]:
    empresa = limpar(vaga.empresa)
    descricao = limpar(vaga.descricao) if empresa in EMPRESAS_NAO_IDENTIFICADAS else ""
    return (limpar(vaga.titulo), empresa, identificar_municipio(vaga.localizacao), descricao)


def chave_de_anuncio(vaga: Vaga) -> tuple[str, Municipio]:
    return (limpar_titulo(vaga.titulo), identificar_municipio(vaga.localizacao))


def chaves_de_anuncio(vaga: Vaga) -> set[tuple[str, Municipio]]:
    titulo, municipio = chave_de_anuncio(vaga)
    return {(titulo, municipio), (limpar_titulo(sem_letras_fora_do_ascii(vaga.titulo)), municipio)}


def limpar_titulo(titulo: str) -> str:
    sem_sufixos = PADRAO_SUFIXO_DE_AGREGADOR.sub("", normalizar(titulo))
    sem_sufixos = PADRAO_SUFIXO_DE_ESTADO.sub("", sem_sufixos)
    return limpar(PADRAO_SUFIXO_DE_AGREGADOR.sub("", sem_sufixos))


def sem_letras_fora_do_ascii(texto: str) -> str:
    return "".join(letra for letra in texto if letra.isascii() or not letra.isalpha())


def limpar(texto: str) -> str:
    return " ".join(PADRAO_PALAVRA.findall(normalizar(texto)))


def palavras_iniciais(texto: str) -> set[str]:
    return set(limpar(texto).split()[:PALAVRAS_COMPARADAS_DA_DESCRICAO])


def palavras_do_texto_inteiro(texto: str) -> set[str]:
    return set(limpar(texto).split())


def palavras_semelhantes(palavras_primeira: set[str], palavras_segunda: set[str]) -> bool:
    if min(len(palavras_primeira), len(palavras_segunda)) < MINIMO_DE_PALAVRAS_PARA_COMPARAR:
        return False
    em_comum = len(palavras_primeira & palavras_segunda)
    total = len(palavras_primeira | palavras_segunda)
    return em_comum / total >= SEMELHANCA_MINIMA_ENTRE_DESCRICOES


def descricoes_semelhantes(primeira: Vaga, segunda: Vaga) -> bool:
    return palavras_semelhantes(
        palavras_iniciais(primeira.descricao), palavras_iniciais(segunda.descricao)
    )


def descricoes_inteiras_semelhantes(primeira: Vaga, segunda: Vaga) -> bool:
    return palavras_semelhantes(
        palavras_do_texto_inteiro(primeira.descricao),
        palavras_do_texto_inteiro(segunda.descricao),
    )


def nome_da_empresa(vaga: Vaga) -> str:
    return PADRAO_NATUREZA_JURIDICA.sub("", limpar(vaga.empresa))


def mesma_empresa_identificada(primeira: Vaga, segunda: Vaga) -> bool:
    nome = nome_da_empresa(primeira)
    return nome not in EMPRESAS_NAO_IDENTIFICADAS and nome == nome_da_empresa(segunda)


def descricao_que_nao_se_compara(primeira: Vaga, segunda: Vaga) -> bool:
    if FONTES_QUE_SO_ENTREGAM_TRECHO & {primeira.fonte, segunda.fonte}:
        return True
    palavras = min(
        len(palavras_iniciais(primeira.descricao)), len(palavras_iniciais(segunda.descricao))
    )
    return palavras < MINIMO_DE_PALAVRAS_PARA_COMPARAR


def titulo_que_distingue_a_vaga(vaga: Vaga) -> bool:
    titulo, _ = chave_de_anuncio(vaga)
    palavras = set(titulo.split()) - PALAVRAS_QUE_NAO_DISTINGUEM_O_TITULO
    return len(palavras) >= MINIMO_DE_PALAVRAS_QUE_DISTINGUEM_O_TITULO


def trecho_e_anuncio(primeira: Vaga, segunda: Vaga) -> tuple[Vaga, Vaga] | None:
    so_entrega_trecho = (
        primeira.fonte in FONTES_QUE_SO_ENTREGAM_TRECHO,
        segunda.fonte in FONTES_QUE_SO_ENTREGAM_TRECHO,
    )
    if so_entrega_trecho == (True, False):
        return primeira, segunda
    if so_entrega_trecho == (False, True):
        return segunda, primeira
    return None


def trecho_contido_no_anuncio(primeira: Vaga, segunda: Vaga) -> bool:
    par = trecho_e_anuncio(primeira, segunda)
    if par is None:
        return False
    trecho, anuncio = par
    palavras = palavras_do_texto_inteiro(PADRAO_RETICENCIAS.sub(" ", trecho.descricao))
    if len(palavras) < MINIMO_DE_PALAVRAS_PARA_COMPARAR:
        return False
    contidas = palavras & palavras_do_texto_inteiro(anuncio.descricao)
    return len(contidas) / len(palavras) >= COBERTURA_MINIMA_DO_TRECHO


def mesma_vaga(primeira: Vaga, segunda: Vaga) -> bool:
    if descricoes_semelhantes(primeira, segunda):
        return True
    if trecho_contido_no_anuncio(primeira, segunda):
        return True
    if descricoes_inteiras_semelhantes(primeira, segunda):
        return True
    if not mesma_empresa_identificada(primeira, segunda):
        return False
    if descricao_que_nao_se_compara(primeira, segunda):
        return titulo_que_distingue_a_vaga(primeira)
    return False


def mesma_empresa_ou_sem_nome(primeira: Vaga, segunda: Vaga) -> bool:
    empresas = {limpar(primeira.empresa), limpar(segunda.empresa)}
    return len(empresas) == 1 or not empresas.isdisjoint(EMPRESAS_NAO_IDENTIFICADAS)


def republicacao_da_mesma_empresa(primeira: Vaga, segunda: Vaga) -> bool:
    return mesma_empresa_ou_sem_nome(primeira, segunda) and descricoes_semelhantes(
        primeira, segunda
    )


def mais_completa(primeira: Vaga, segunda: Vaga) -> Vaga:
    identificadas = (
        nome_da_empresa(primeira) not in EMPRESAS_NAO_IDENTIFICADAS,
        nome_da_empresa(segunda) not in EMPRESAS_NAO_IDENTIFICADAS,
    )
    if identificadas == (False, True):
        return segunda
    if identificadas == (True, False):
        return primeira
    informa_modalidade = (primeira.modalidade is not None, segunda.modalidade is not None)
    if informa_modalidade == (False, True):
        return segunda
    if informa_modalidade == (True, False):
        return primeira
    so_entrega_trecho = (
        primeira.fonte in FONTES_QUE_SO_ENTREGAM_TRECHO,
        segunda.fonte in FONTES_QUE_SO_ENTREGAM_TRECHO,
    )
    if so_entrega_trecho == (True, False):
        return segunda
    if so_entrega_trecho == (False, True):
        return primeira
    return segunda if len(segunda.descricao) > len(primeira.descricao) else primeira


def remover_duplicatas(vagas: list[Vaga]) -> list[Vaga]:
    escolhidas: dict[tuple[str, str, Municipio, str], Vaga] = {}
    for vaga in vagas:
        chave = chave_de_duplicata(vaga)
        escolhidas[chave] = mais_completa(escolhidas[chave], vaga) if chave in escolhidas else vaga
    return remover_republicacoes(list(escolhidas.values()))


def remover_republicacoes(vagas: list[Vaga]) -> list[Vaga]:
    escolhidas: list[Vaga] = []
    posicoes_por_anuncio: dict[tuple[str, Municipio], list[int]] = {}
    for vaga in vagas:
        chaves = chaves_de_anuncio(vaga)
        posicoes = sorted(
            {posicao for chave in chaves for posicao in posicoes_por_anuncio.get(chave, [])}
        )
        repetida = next(
            (posicao for posicao in posicoes if mesma_vaga(escolhidas[posicao], vaga)),
            None,
        )
        if repetida is None:
            for chave in chaves:
                posicoes_por_anuncio.setdefault(chave, []).append(len(escolhidas))
            escolhidas.append(vaga)
        else:
            escolhidas[repetida] = mais_completa(escolhidas[repetida], vaga)
    return escolhidas


def remover_republicacoes_de(
    vagas: list[Vaga],
    ja_conhecidas: list[Vaga],
    e_republicacao: Callable[[Vaga, Vaga], bool] = mesma_vaga,
) -> list[Vaga]:
    conhecidas_por_anuncio: dict[tuple[str, Municipio], list[Vaga]] = {}
    for conhecida in ja_conhecidas:
        for chave in chaves_de_anuncio(conhecida):
            conhecidas_por_anuncio.setdefault(chave, []).append(conhecida)
    return [
        vaga
        for vaga in vagas
        if not any(
            e_republicacao(vaga, conhecida)
            for chave in chaves_de_anuncio(vaga)
            for conhecida in conhecidas_por_anuncio.get(chave, [])
        )
    ]
