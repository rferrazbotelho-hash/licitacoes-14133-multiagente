export interface InstitutionalProfile {
  prefeitura_nome: string;
  cnpj: string;
  endereco: string;
  municipio_uf: string;
  secretaria_demandante: string;
  secretario_nome: string;
  secretario_cargo: string;
  agente_contratacao_nome: string;
  agente_contratacao_cargo: string;
  prefeito_nome: string;
  prefeito_cargo: string;
  brasao_filename?: string | null;
}

export interface ItemInput {
  item: number;
  descricao: string;
  unidade: string;
  quantidade: number;
  codigo_catalogo?: string | null;
}

export interface QuickParams {
  modalidade: string;
  criterio_julgamento: string;
  exercicio_financeiro: number;
  numero_processo: string;
  objeto_resumido?: string | null;
  prazo_entrega_dias: number;
  vigencia_meses: number;
  dotacao_orcamentaria: string;
  usar_sistema_registro_precos: boolean;
}

export interface PriceQuote {
  fonte: string;
  numero_controle_pncp?: string | null;
  orgao_nome: string;
  orgao_cnpj?: string | null;
  uf?: string | null;
  municipio?: string | null;
  fornecedor_nome?: string | null;
  fornecedor_cnpj?: string | null;
  descricao_encontrada: string;
  unidade_encontrada?: string | null;
  valor_unitario: number;
  data_referencia?: string | null;
  link_auditoria?: string | null;
  anexo_pdf_local?: string | null;
  anexo_pdf_nome?: string | null;
  descartado_outlier: boolean;
  motivo_descarte?: string | null;
}

export interface ManualQuoteInput {
  item_numero: number;
  fornecedor_nome: string;
  fornecedor_cnpj?: string;
  orgao_ou_fonte: string;
  valor_unitario: number;
  data_referencia: string;
  link_auditoria?: string;
  observacao?: string;
}

export interface ItemPricingResult {
  item: number;
  descricao: string;
  unidade: string;
  quantidade: number;
  codigo_catalogo?: string | null;
  status: "COTADO_PNCP" | "COTADO_MANUAL" | "COTADO_MISTO" | "PENDENTE_COTACAO_MANUAL" | string;
  cotacoes: PriceQuote[];
  total_amostras_brutas: number;
  total_amostras_validas: number;
  outliers_removidos: number;
  media_bruta?: number | null;
  media_saneada?: number | null;
  mediana_saneada?: number | null;
  desvio_padrao?: number | null;
  coeficiente_variacao_pct?: number | null;
  metodo_escolhido: string;
  preco_unitario_referencia: number;
  preco_total_estimado: number;
  observacoes_auditoria: string[];
}

export interface PricingSummary {
  itens: ItemPricingResult[];
  valor_global_estimado: number;
  itens_cotados_pncp: number;
  itens_cotados_manual: number;
  itens_pendentes: number;
  anexos_baixados: Array<{
    item: number;
    filename: string;
    local_path?: string;
    orgao: string;
    numero_controle_pncp?: string;
    link_auditoria?: string;
  }>;
  alertas_pncp: string[];
  data_pesquisa: string;
}

export type AgentStatus = "pending" | "running" | "completed" | "warning" | "error";

export interface PreviewSection {
  type: "doc_title" | "heading" | "paragraph" | "bullets" | "callout" | "kv_table" | "table" | "signatures";
  title?: string;
  subtitle?: string | null;
  legal_basis?: string | null;
  level?: number;
  text?: string;
  bold_prefix?: string | null;
  items?: string[];
  alert?: boolean;
  rows?: unknown[];
  headers?: string[];
  landscape?: boolean;
  highlight_last_row?: boolean;
  location_date?: string;
  signers?: Array<{ name: string; role: string }>;
}

export interface DocumentArtifact {
  bot_id: number;
  bot_key: string;
  title: string;
  legal_basis: string;
  filename: string;
  status: AgentStatus;
  started_at?: string | null;
  finished_at?: string | null;
  summary?: string | null;
  preview_sections: PreviewSection[];
  warnings: string[];
  error_message?: string | null;
}

export interface LogEntry {
  timestamp: string;
  bot_id?: number | null;
  level: "info" | "success" | "warning" | "error" | string;
  message: string;
}

export interface ProcessState {
  process_id: string;
  created_at: string;
  updated_at: string;
  status: "queued" | "running" | "completed" | "completed_with_warnings" | "error" | string;
  current_bot: number;
  progress_pct: number;
  profile: InstitutionalProfile;
  params: QuickParams;
  items: ItemInput[];
  objeto_consolidado: string;
  pricing?: PricingSummary | null;
  documents: DocumentArtifact[];
  logs: LogEntry[];
  zip_filename?: string | null;
  zip_ready: boolean;
}

export interface ProcessListItem {
  process_id: string;
  numero_processo: string;
  objeto_consolidado: string;
  status: string;
  created_at: string;
  total_itens: number;
  valor_global_estimado: number;
  zip_ready: boolean;
}
