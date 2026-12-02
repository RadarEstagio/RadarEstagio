import re
import unicodedata
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator
from pydantic.json_schema import SkipJsonSchema

from radar.domain.areas import AREAS_POR_NOME, SUBAREAS, normalizar
from radar.domain.texto import sem_caracteres_invalidos


class Modalidade(StrEnum):
    REMOTO = "remoto"
    PRESENCIAL = "presencial"
    HIBRIDO = "hibrido"
    INDIFERENTE = "indiferente"


AreaDeInteresse = StrEnum("AreaDeInteresse", {valor.upper(): valor for valor in SUBAREAS})
PRIMEIRO_PERIODO = 1
ULTIMO_PERIODO_PLAUSIVEL = 12
PADRAO_ANO_E_MES = re.compile(r"(20\d\d)-(\d\d)")
MESES_DO_ANO = 12


class NivelCompatibilidade(StrEnum):
    COMPATIVEL = "compativel"
    PARCIAL = "parcial"
    INCOMPATIVEL = "incompativel"


type ChaveDaVaga = tuple[str, str]
type ChaveDaEntrega = tuple[UUID, str, str]


class OrigemDoAnuncio(BaseModel):
    parceiro: str | None = None
    id_do_parceiro: str | None = None
    dominio: str | None = None

    def identificada(self) -> bool:
        return bool(self.parceiro or self.id_do_parceiro or self.dominio)


class Vaga(BaseModel):
    id_externo: str
    fonte: str
    titulo: str
    empresa: str
    localizacao: str
    descricao: str
    url: str
    publicada_em: datetime
    modalidade: Modalidade | None = None
    descricao_completa: bool = True
    origem: OrigemDoAnuncio | None = None

    @field_validator("id_externo", "fonte", "titulo", "empresa", "localizacao", "descricao", "url")
    @classmethod
    def remover_caracteres_invalidos(cls, texto: str) -> str:
        return sem_caracteres_invalidos(texto)

    def chave(self) -> ChaveDaVaga:
        return (self.fonte, self.id_externo)

    def identidade(self) -> str:
        return f"{self.fonte}:{self.id_externo}"


class ExtracaoDaVaga(BaseModel):
    id_vaga: str
    area_da_vaga: str | None
    areas_da_vaga: list[str] = Field(default_factory=list)
    cursos_aceitos: list[str] = Field(default_factory=list)
    aceita_qualquer_curso: bool = False
    periodo_minimo: int | None = None
    formatura_a_partir_de: str | None = None
    formatura_ate: str | None = None
    experiencia_minima_anos: int | None = None
    experiencia_desejavel: bool = False
    habilidades_obrigatorias: list[str] = Field(default_factory=list)
    habilidades_principais: list[str] = Field(default_factory=list)
    habilidades_desejaveis: list[str] = Field(default_factory=list)
    modalidade: str | None = None
    residencia_exigida: list[str] = Field(default_factory=list)
    alerta_pegadinha: str | None = None
    descricao_completa: SkipJsonSchema[bool | None] = None
    raciocinio_do_lote: SkipJsonSchema[str | None] = None

    @field_validator("id_vaga", "modalidade", "alerta_pegadinha", "raciocinio_do_lote")
    @classmethod
    def remover_caracteres_invalidos(cls, texto: str | None) -> str | None:
        return texto if texto is None else sem_caracteres_invalidos(texto)

    @field_validator(
        "areas_da_vaga",
        "cursos_aceitos",
        "habilidades_obrigatorias",
        "habilidades_principais",
        "habilidades_desejaveis",
        "residencia_exigida",
    )
    @classmethod
    def remover_caracteres_invalidos_das_listas(cls, textos: list[str]) -> list[str]:
        return [sem_caracteres_invalidos(texto) for texto in textos]

    @field_validator("area_da_vaga", mode="before")
    @classmethod
    def reconhecer_area(cls, valor: object) -> str | None:
        if not isinstance(valor, str):
            return None
        area = normalizar(valor)
        return area if area in AREAS_POR_NOME else None

    @field_validator("formatura_a_partir_de", "formatura_ate", mode="before")
    @classmethod
    def reconhecer_ano_e_mes(cls, valor: object) -> str | None:
        if not isinstance(valor, str):
            return None
        encontrado = PADRAO_ANO_E_MES.fullmatch(valor.strip())
        if encontrado is None or not 1 <= int(encontrado.group(2)) <= MESES_DO_ANO:
            return None
        return encontrado.group(0)

    @field_validator("periodo_minimo")
    @classmethod
    def descartar_periodo_implausivel(cls, valor: int | None) -> int | None:
        if valor is None or PRIMEIRO_PERIODO <= valor <= ULTIMO_PERIODO_PLAUSIVEL:
            return valor
        return None

    def leu_menos_que(self, vaga: Vaga) -> bool:
        return self.descricao_completa is False and vaga.descricao_completa

    def modalidade_reconhecida(self) -> Modalidade | None:
        if not self.modalidade:
            return None
        sem_acentos = (
            unicodedata.normalize("NFKD", self.modalidade).encode("ascii", "ignore").decode("ascii")
        )
        try:
            return Modalidade(sem_acentos.strip().casefold())
        except ValueError:
            return None


class Perfil(BaseModel):
    curso: str
    periodo: int = Field(ge=1)
    habilidades: list[str]
    cidade: str
    modalidade: Modalidade
    areas_de_interesse: list[AreaDeInteresse] = Field(default_factory=list)
    areas_recusadas: list[AreaDeInteresse] = Field(default_factory=list)
    pessoa_com_deficiencia: bool | None = None

    def nome_da_cidade(self) -> str:
        return self.cidade.split(",")[0].strip()


class MotivoDeRecusa(StrEnum):
    NOTA = "motivo_nota"
    AREA = "motivo_area"
    EXIGENCIA = "motivo_exigencia"
    LOGISTICA = "motivo_logistica"
    REPETIDA = "motivo_repetida"
    ENCERRADA = "motivo_encerrada"


class BotaoDeFeedback(BaseModel):
    rotulo: str = Field(min_length=1)
    dados: str = Field(min_length=1, max_length=64)


class PerguntaDeFeedback(BaseModel):
    texto: str = Field(min_length=1)
    linhas_de_botoes: list[list[BotaoDeFeedback]] = Field(min_length=1)


class Usuario(BaseModel):
    id: UUID
    perfil: Perfil
    chat_id: str = Field(min_length=1)
    sem_recomendacao_desde: datetime | None = None
    silencio_avisado_em: datetime | None = None
    ultimo_dia_atendido: date | None = None


class ResultadoMatch(BaseModel):
    vaga: Vaga
    nota: int = Field(ge=0, le=100)
    requisitos_atendidos: list[str] = Field(default_factory=list)
    requisitos_nao_atendidos: list[str] = Field(default_factory=list)
    diferenciais_nao_atendidos: list[str] = Field(default_factory=list)
    requisitos_tecnicos_analisados: bool = False
    pontos_a_favor: list[str] = Field(default_factory=list)
    pontos_contra: list[str] = Field(default_factory=list)
    avisos_objetivos: list[str] = Field(default_factory=list)
    alerta_pegadinha: str | None = None
    nota_antes_dos_limites_objetivos: int | None = Field(default=None, ge=0, le=100)
    prioritaria_para_pcd: bool = False

    def criterio_de_ranking(self) -> tuple[bool, int, int]:
        if self.nota_antes_dos_limites_objetivos is None:
            return self.prioritaria_para_pcd, self.nota, self.nota
        return self.prioritaria_para_pcd, self.nota, self.nota_antes_dos_limites_objetivos


class ProblemaJulgado(StrEnum):
    NENHUM = "nenhum"
    OUTRA_AREA = "outra_area"
    EXIGE_DEMAIS = "exige_demais"
    LOGISTICA = "logistica"
    REPETIDA = "repetida"
    ANUNCIO_FRACO = "anuncio_fraco"


class Julgamento(BaseModel):
    id_vaga: str
    relevante: bool
    nota_juiz: int = Field(ge=0, le=100)
    problema: ProblemaJulgado = ProblemaJulgado.NENHUM
    motivo: str = ""


class EntregaParaJulgar(BaseModel):
    perfil_id: UUID
    perfil: Perfil
    vaga: Vaga
    enviada_em: datetime
    nota_do_radar: int | None = None
    feedback: str | None = None
    motivo_do_feedback: str | None = None

    def chave(self) -> ChaveDaEntrega:
        return (self.perfil_id, self.vaga.fonte, self.vaga.id_externo)


class EntregaJulgada(BaseModel):
    entrega: EntregaParaJulgar
    julgamento: Julgamento


class ResultadoDoJulgamento(BaseModel):
    modelo: str
    dias: int
    entregas_no_periodo: int
    amostradas: int
    sem_julgamento: int = 0
    ultimo_erro: str = ""
    julgadas: list[EntregaJulgada] = Field(default_factory=list)

    def nada_foi_julgado(self) -> bool:
        return self.amostradas > 0 and not self.julgadas


class RecusasDoUsuario(BaseModel):
    areas: list[AreaDeInteresse] = Field(default_factory=list)
    vagas_que_nao_voltam: list[Vaga] = Field(default_factory=list)


class Recomendacao(BaseModel):
    resultado: ResultadoMatch
    token: UUID = Field(default_factory=uuid4)


class AberturaSemResposta(BaseModel):
    token: UUID
    titulo: str
    empresa: str


class UtilidadeSemanal(BaseModel):
    semana: str
    parcial: bool
    ativados: int
    com_utilidade: int

    def percentual(self) -> float | None:
        return 100 * self.com_utilidade / self.ativados if self.ativados else None


class UtilidadePorArea(BaseModel):
    semana: str
    parcial: bool
    area: str
    ativados: int
    com_utilidade: int

    def percentual(self) -> float | None:
        if not self.ativados:
            return None
        return 100 * self.com_utilidade / self.ativados


class FatoUtilidadeSemanal(BaseModel):
    semana: str
    parcial: bool
    perfil_id: str
    curso: str
    com_utilidade: bool


class EventosDoSite(BaseModel):
    visitantes: int
    contas: int
    horas_no_teto: int


class PausaAtual(BaseModel):
    motivo: str
    total: int


class RecusasPorGrupo(BaseModel):
    grupo: str
    entregas: int
    recusas: int
    recusas_da_nota: int


class VisitasPorOrigem(BaseModel):
    origem: str
    visitas: int


class FunilDaCoorte(BaseModel):
    etapas: dict[str, int] = Field(default_factory=dict)
    visitas_por_origem: list[VisitasPorOrigem] = Field(default_factory=list)
    utilidade_semanal: list[UtilidadeSemanal] = Field(default_factory=list)
    utilidade_por_area: list[UtilidadePorArea] = Field(default_factory=list)
    pausas_atuais: list[PausaAtual] = Field(default_factory=list)
    recusas_por_grupo: list[RecusasPorGrupo] = Field(default_factory=list)
    dias: int = Field(ge=1)
    perfis_criados: int
    perfis_vinculados: int
    perfis_ativados: int
    perfis_com_vaga_aberta: int
    perfis_com_vaga_util: int
    perfis_com_candidatura: int
    vagas_enviadas: int
    vagas_abertas: int
    vagas_uteis: int
    vagas_irrelevantes: int
    candidaturas: int
    vagas_extraidas: int
    recomendacoes_elegiveis_feedback: int = 0
    recomendacoes_com_feedback: int = 0
    perfis_na_coorte: int = 0
    perfis_sem_entrega: int = 0
    mediana_segundos_ate_entrega: float | None = None
    perfis_sem_abertura: int = 0
    mediana_segundos_ate_abertura: float | None = None
    recusas_por_motivo: dict[str, int] = Field(default_factory=dict)

    def vagas_extraidas_por_ativado(self) -> float | None:
        if not self.perfis_ativados:
            return None
        return self.vagas_extraidas / self.perfis_ativados
