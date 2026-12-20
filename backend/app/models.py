from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class InstitutionalProfile(BaseModel):
    prefeitura_nome: str = Field(
        default="Prefeitura Municipal de Modelo",
        description="Nome oficial da Prefeitura Municipal",
    )
    cnpj: str = Field(
        default="00.000.000/0001-00",
        description="CNPJ da Prefeitura",
    )
    endereco: str = Field(
        default="Praça da Matriz, nº 100, Centro — CEP 00000-000",
        description="Endereço completo da sede administrativa",
    )
    municipio_uf: str = Field(
        default="Modelo/MG",
        description="Município e UF para local/data e foro da comarca",
    )
    secretaria_demandante: str = Field(
        default="Secretaria Municipal de Administração e Planejamento",
        description="Nome da Secretaria requisitante",
    )
    secretario_nome: str = Field(
        default="João Carlos da Silva",
        description="Nome completo do Secretário Demandante",
    )
    secretario_cargo: str = Field(
        default="Secretário Municipal de Administração",
        description="Cargo do Secretário Demandante",
    )
    agente_contratacao_nome: str = Field(
        default="Maria Fernanda Oliveira",
        description="Nome do Agente de Contratação / Pregoeiro",
    )
    agente_contratacao_cargo: str = Field(
        default="Agente de Contratação — Portaria nº 012/2026",
        description="Cargo/Portaria do Agente de Contratação",
    )
    prefeito_nome: str = Field(
        default="Roberto Almeida Santos",
        description="Nome completo do Prefeito Municipal",
    )
    prefeito_cargo: str = Field(
        default="Prefeito Municipal",
        description="Cargo do Chefe do Executivo",
    )
    brasao_filename: Optional[str] = Field(
        default=None,
        description="Nome do arquivo do brasão salvo no servidor",
    )


class ItemInput(BaseModel):
    item: int = Field(..., ge=1, description="Número sequencial do item")
    descricao: str = Field(..., min_length=2, description="Descrição detalhada do item ou serviço")
    unidade: str = Field(..., min_length=1, description="Unidade de medida (UN, CX, RESMA, M2, SERV, etc.)")
    quantidade: float = Field(..., gt=0, description="Quantidade estimada")
    codigo_catalogo: Optional[str] = Field(
        default=None,
        description="Código CATMAT ou CATSER opcional para refinar a busca no PNCP/Compras.gov.br",
    )


class QuickParams(BaseModel):
    modalidade: str = Field(
        default="Pregão Eletrônico",
        description="Modalidade licitatória conforme Art. 28 ou contratação direta (Art. 75)",
    )
    criterio_julgamento: str = Field(
        default="Menor Preço por Item",
        description="Critério de julgamento (Art. 33)",
    )
    exercicio_financeiro: int = Field(
        default=2026,
        ge=2024,
        le=2035,
        description="Exercício financeiro da contratação",
    )
    numero_processo: str = Field(
        default="001/2026",
        description="Número do Processo Administrativo",
    )
    objeto_resumido: Optional[str] = Field(
        default=None,
        description="Resumo opcional do objeto; se vazio, inferido da lista de itens",
    )
    prazo_entrega_dias: int = Field(
        default=15,
        ge=1,
        le=365,
        description="Prazo padrão de entrega/execução em dias úteis",
    )
    vigencia_meses: int = Field(
        default=12,
        ge=1,
        le=60,
        description="Prazo de vigência contratual em meses",
    )
    dotacao_orcamentaria: str = Field(
        default="A ser certificada pelo Setor de Contabilidade — Exercício vigente (Art. 18, caput e Art. 150 da Lei nº 14.133/2021)",
        description="Informação de dotação orçamentária",
    )
    usar_sistema_registro_precos: bool = Field(
        default=False,
        description="Indica se a contratação será processada via Sistema de Registro de Preços (SRP)",
    )


class PriceQuote(BaseModel):
    fonte: str = Field(..., description="PNCP_COMPRA, PNCP_ATA, PNCP_CONTRATO, COMPRAS_GOV ou COTACAO_MANUAL")
    numero_controle_pncp: Optional[str] = None
    orgao_nome: str
    orgao_cnpj: Optional[str] = None
    uf: Optional[str] = None
    municipio: Optional[str] = None
    fornecedor_nome: Optional[str] = None
    fornecedor_cnpj: Optional[str] = None
    descricao_encontrada: str
    unidade_encontrada: Optional[str] = None
    valor_unitario: float = Field(..., gt=0)
    data_referencia: Optional[str] = None
    link_auditoria: Optional[str] = None
    anexo_pdf_local: Optional[str] = None
    anexo_pdf_nome: Optional[str] = None
    descartado_outlier: bool = False
    motivo_descarte: Optional[str] = None


class ManualQuoteInput(BaseModel):
    item_numero: int = Field(..., ge=1)
    fornecedor_nome: str = Field(..., min_length=2)
    fornecedor_cnpj: Optional[str] = None
    orgao_ou_fonte: str = Field(default="Cotação Direta com Fornecedor (Art. 23, § 1º, IV)")
    valor_unitario: float = Field(..., gt=0)
    data_referencia: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))
    link_auditoria: Optional[str] = None
    observacao: Optional[str] = None


class ItemPricingResult(BaseModel):
    item: int
    descricao: str
    unidade: str
    quantidade: float
    codigo_catalogo: Optional[str] = None
    status: str = Field(
        default="PENDENTE_COTACAO_MANUAL",
        description="COTADO_PNCP | COTADO_MANUAL | COTADO_MISTO | PENDENTE_COTACAO_MANUAL",
    )
    cotacoes: list[PriceQuote] = Field(default_factory=list)
    total_amostras_brutas: int = 0
    total_amostras_validas: int = 0
    outliers_removidos: int = 0
    media_bruta: Optional[float] = None
    media_saneada: Optional[float] = None
    mediana_saneada: Optional[float] = None
    desvio_padrao: Optional[float] = None
    coeficiente_variacao_pct: Optional[float] = None
    metodo_escolhido: str = "Pendente de Cotação"
    preco_unitario_referencia: float = 0.0
    preco_total_estimado: float = 0.0
    observacoes_auditoria: list[str] = Field(default_factory=list)


class PricingSummary(BaseModel):
    itens: list[ItemPricingResult] = Field(default_factory=list)
    valor_global_estimado: float = 0.0
    itens_cotados_pncp: int = 0
    itens_cotados_manual: int = 0
    itens_pendentes: int = 0
    anexos_baixados: list[dict[str, Any]] = Field(default_factory=list)
    alertas_pncp: list[str] = Field(default_factory=list)
    data_pesquisa: str = Field(default_factory=lambda: datetime.now().strftime("%d/%m/%Y %H:%M"))


class AgentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    WARNING = "warning"
    ERROR = "error"


class DocumentArtifact(BaseModel):
    bot_id: int
    bot_key: str
    title: str
    legal_basis: str
    filename: str
    status: AgentStatus = AgentStatus.PENDING
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    summary: Optional[str] = None
    preview_sections: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None


class LogEntry(BaseModel):
    timestamp: str
    bot_id: Optional[int] = None
    level: str = "info"  # info | success | warning | error
    message: str


class CreateProcessRequest(BaseModel):
    profile: Optional[InstitutionalProfile] = None
    items: list[ItemInput] = Field(..., min_length=1)
    params: QuickParams = Field(default_factory=QuickParams)
    manual_quotes: list[ManualQuoteInput] = Field(default_factory=list)


class ProcessState(BaseModel):
    process_id: str
    created_at: str
    updated_at: str
    status: str = "queued"  # queued | running | completed | completed_with_warnings | error
    current_bot: int = 0
    progress_pct: int = 0
    profile: InstitutionalProfile
    params: QuickParams
    items: list[ItemInput]
    objeto_consolidado: str = ""
    pricing: Optional[PricingSummary] = None
    documents: list[DocumentArtifact] = Field(default_factory=list)
    logs: list[LogEntry] = Field(default_factory=list)
    zip_filename: Optional[str] = None
    zip_ready: bool = False
    shared_context: dict[str, Any] = Field(default_factory=dict)
