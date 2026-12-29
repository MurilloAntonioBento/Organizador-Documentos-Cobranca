export type BatchStatus =
  | "processing"
  | "completed"
  | "completed_with_errors"
  | "failed";

export type DocumentStatus =
  | "pending"
  | "processing"
  | "classified"
  | "needs_review"
  | "error"
  | "skipped";

export type CategoriaDocumento =
  | "Nota Fiscal"
  | "Comprovante"
  | "Boleto"
  | "Extrato"
  | "Outros";

export type TipoAlerta = "duplicidade" | "competencia_divergente";

export interface AlertaDocumento {
  ativo: boolean;
  tipos: TipoAlerta[];
  mensagem: string | null;
}

export interface DocumentoItem {
  doc_id: string;
  arquivo_original: string;
  sha256: string | null;
  extraction_mode: "text" | "multimodal" | null;
  status: DocumentStatus;
  cliente_identificado: string | null;
  categoria: CategoriaDocumento | null;
  competencia: string | null;
  nome_sugerido: string | null;
  confianca: number | null;
  justificativa: string | null;
  alerta: AlertaDocumento;
  retryable: boolean;
  erro_motivo: string | null;
}

export interface PresetChecklist {
  preset_id: string;
  nome: string;
  categorias_obrigatorias: CategoriaDocumento[];
}

export interface ChecklistItem {
  categoria: CategoriaDocumento;
  status: "OK" | "Pendente";
  quantidade: number;
}

export interface ChecklistCliente {
  cliente_identificado: string;
  itens: ChecklistItem[];
  pendencias: CategoriaDocumento[];
}

export interface MensagemWhatsApp {
  cliente_identificado: string;
  mensagem: string;
  requer_revisao: boolean;
  motivo_revisao: string | null;
}

export interface MetricasBatch {
  total_arquivos_processados: number;
  pendencias_encontradas: number;
  tempo_economizado_minutos: number;
}

export interface ProgressoBatch {
  total: number;
  concluidos: number;
}

export interface BatchResponse {
  batch_id: string;
  status: BatchStatus;
  preset_id: string;
  competencia_referencia: string;
  telefone_whatsapp: string | null;
  progresso: ProgressoBatch;
  metricas: MetricasBatch;
  documentos: DocumentoItem[];
  checklists: ChecklistCliente[];
  mensagens_whatsapp: MensagemWhatsApp[];
  created_at: string;
  expires_at: string;
}

export interface UpdateDocumentoPayload {
  nome_sugerido?: string | null;
  categoria?: CategoriaDocumento | null;
  cliente_identificado?: string | null;
  competencia?: string | null;
}

export interface HealthResponse {
  status: "ok";
  gemini_configured: boolean;
}
