from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field


class BatchStatus(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"


class DocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    CLASSIFIED = "classified"
    NEEDS_REVIEW = "needs_review"
    ERROR = "error"
    SKIPPED = "skipped"


class CategoriaDocumento(str, Enum):
    NOTA_FISCAL = "Nota Fiscal"
    COMPROVANTE = "Comprovante"
    BOLETO = "Boleto"
    EXTRATO = "Extrato"
    OUTROS = "Outros"


TipoAlerta = Literal["duplicidade", "competencia_divergente"]
ExtractionMode = Literal["text", "multimodal"]


class AlertaDocumentoAPI(BaseModel):
    ativo: bool = False
    tipos: list[TipoAlerta] = Field(default_factory=list)
    mensagem: Optional[str] = None


class DocumentoClassificado(BaseModel):
    """Schema estrito exigido da API Gemini via response_schema.

    Alertas de duplicidade e competência divergente são calculados exclusivamente
    de forma determinística em backend/app/domain/rules.py.
    """

    cliente_identificado: str = Field(
        min_length=1,
        max_length=160,
        description=(
            "Nome ou razão social do cliente identificado no documento. "
            "Se ausente, usar 'Cliente Não Identificado'."
        ),
    )
    categoria: CategoriaDocumento
    competencia: str = Field(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Mês/Ano do documento no formato YYYY-MM.",
    )
    nome_sugerido: str = Field(
        min_length=1,
        max_length=180,
        description="Nome padronizado no formato YYYY-MM_ClienteSemEspacos_CategoriaSemEspacos.<ext>.",
    )
    confianca: int = Field(ge=0, le=100, description="Nível de certeza de 0 a 100.")
    justificativa: str = Field(
        min_length=1,
        max_length=200,
        description="Explicação curta de 1 linha do motivo da classificação.",
    )


class DocumentoResponse(BaseModel):
    doc_id: str
    arquivo_original: str
    sha256: Optional[str] = None
    extraction_mode: Optional[ExtractionMode] = None
    status: DocumentStatus
    cliente_identificado: Optional[str] = None
    categoria: Optional[CategoriaDocumento] = None
    competencia: Optional[str] = None
    nome_sugerido: Optional[str] = None
    confianca: Optional[int] = None
    justificativa: Optional[str] = None
    alerta: AlertaDocumentoAPI = Field(default_factory=AlertaDocumentoAPI)
    retryable: bool = False
    erro_motivo: Optional[str] = None


class DocumentoRecord(DocumentoResponse):
    stored_path: Optional[str] = None
    mime_type: Optional[str] = None
    extension: str = ""
    text_hash: Optional[str] = None
    cache_key: Optional[str] = None


class PresetChecklist(BaseModel):
    preset_id: str
    nome: str
    categorias_obrigatorias: list[CategoriaDocumento]


class ChecklistItemResponse(BaseModel):
    categoria: CategoriaDocumento
    status: Literal["OK", "Pendente"]
    quantidade: int


class ChecklistClienteResponse(BaseModel):
    cliente_identificado: str
    itens: list[ChecklistItemResponse]
    pendencias: list[CategoriaDocumento]


class MensagemWhatsAppResponse(BaseModel):
    cliente_identificado: str
    mensagem: str
    requer_revisao: bool = False
    motivo_revisao: Optional[str] = None


class MetricasBatchResponse(BaseModel):
    total_arquivos_processados: int = 0
    pendencias_encontradas: int = 0
    tempo_economizado_minutos: int = 0


class ProgressoBatchResponse(BaseModel):
    total: int = 0
    concluidos: int = 0


class BatchResponse(BaseModel):
    batch_id: str
    status: BatchStatus
    preset_id: str
    competencia_referencia: str
    telefone_whatsapp: Optional[str] = None
    progresso: ProgressoBatchResponse
    metricas: MetricasBatchResponse
    documentos: list[DocumentoResponse]
    checklists: list[ChecklistClienteResponse] = Field(default_factory=list)
    mensagens_whatsapp: list[MensagemWhatsAppResponse] = Field(default_factory=list)
    created_at: datetime
    expires_at: datetime


class BatchRecord(BaseModel):
    batch_id: str
    status: BatchStatus
    preset_id: str
    competencia_referencia: str
    telefone_whatsapp: Optional[str] = None
    progresso: ProgressoBatchResponse
    metricas: MetricasBatchResponse
    documentos: list[DocumentoRecord]
    checklists: list[ChecklistClienteResponse] = Field(default_factory=list)
    mensagens_whatsapp: list[MensagemWhatsAppResponse] = Field(default_factory=list)
    created_at: datetime
    expires_at: datetime
    batch_dir: str

    def to_response(self) -> BatchResponse:
        return BatchResponse(
            batch_id=self.batch_id,
            status=self.status,
            preset_id=self.preset_id,
            competencia_referencia=self.competencia_referencia,
            telefone_whatsapp=self.telefone_whatsapp,
            progresso=self.progresso,
            metricas=self.metricas,
            documentos=[
                DocumentoResponse.model_validate(doc.model_dump(exclude={"stored_path", "mime_type", "extension", "text_hash"}))
                for doc in self.documentos
            ],
            checklists=self.checklists,
            mensagens_whatsapp=self.mensagens_whatsapp,
            created_at=self.created_at,
            expires_at=self.expires_at,
        )


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    gemini_configured: bool


class UpdateDocumentoRequest(BaseModel):
    nome_sugerido: Optional[str] = None
    categoria: Optional[CategoriaDocumento] = None
    cliente_identificado: Optional[str] = None
    competencia: Optional[str] = None
