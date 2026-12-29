from __future__ import annotations

import re
from collections import defaultdict
from typing import Callable

from app.domain.sanitizer import sanitize_filename_preserving_ext, slug_key
from app.domain.presets import get_preset
from app.domain.whatsapp import build_whatsapp_message
from app.schemas import (
    AlertaDocumentoAPI,
    BatchRecord,
    BatchStatus,
    CategoriaDocumento,
    ChecklistClienteResponse,
    ChecklistItemResponse,
    DocumentoRecord,
    DocumentStatus,
    MensagemWhatsAppResponse,
    MetricasBatchResponse,
    ProgressoBatchResponse,
    TipoAlerta,
)

VALID_STATUSES = (DocumentStatus.CLASSIFIED, DocumentStatus.NEEDS_REVIEW)
SINGLETON_CATEGORIES = (CategoriaDocumento.EXTRATO,)
COMPETENCIA_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def should_require_review(doc: DocumentoRecord) -> bool:
    return (
        doc.confianca is None
        or doc.confianca < 80
        or slug_key(doc.cliente_identificado or "") == "cliente-nao-identificado"
        or doc.categoria is None
        or not COMPETENCIA_RE.match((doc.competencia or "").strip())
        or not doc.extension
        or sanitize_filename_preserving_ext(
            doc.nome_sugerido or "", doc.extension
        )
        is None
    )


def _competencia_relation(doc_comp: str, ref_comp: str) -> str:
    if doc_comp < ref_comp:
        return "mês anterior"
    if doc_comp > ref_comp:
        return "mês posterior"
    return "divergente"


def group_valid_docs_by_client(
    valid_docs: list[DocumentoRecord],
) -> list[tuple[str, str, list[DocumentoRecord]]]:
    """Agrupa documentos válidos por `cliente_chave` mantendo o 1º nome exibível."""
    groups: dict[str, list[DocumentoRecord]] = defaultdict(list)
    display_names: dict[str, str] = {}

    for doc in valid_docs:
        raw_name = (doc.cliente_identificado or "").strip() or "Cliente Não Identificado"
        key = slug_key(raw_name)
        if key not in display_names:
            display_names[key] = raw_name
        groups[key].append(doc)

    return [(key, display_names[key], groups[key]) for key in sorted(groups.keys())]


def recompute_batch(
    batch: BatchRecord,
    whatsapp_builder: Callable[[str, str, ChecklistClienteResponse, list[DocumentoRecord]], str] | None = build_whatsapp_message,
) -> BatchRecord:
    preset = get_preset(batch.preset_id)
    valid_docs = [d for d in batch.documentos if d.status in VALID_STATUSES]
    error_docs = [d for d in batch.documentos if d.status == DocumentStatus.ERROR]

    # Reset determinístico de alertas antes do recálculo.
    for doc in batch.documentos:
        doc.alerta = AlertaDocumentoAPI()

    # Índices de duplicidade entre documentos válidos.
    by_sha: dict[str, list[DocumentoRecord]] = defaultdict(list)
    by_text_hash: dict[str, list[DocumentoRecord]] = defaultdict(list)
    by_singleton_tuple: dict[tuple[str, str, str], list[DocumentoRecord]] = defaultdict(list)

    for doc in valid_docs:
        if doc.sha256:
            by_sha[doc.sha256].append(doc)
        if doc.extraction_mode == "text" and doc.text_hash:
            by_text_hash[doc.text_hash].append(doc)
        if doc.categoria in SINGLETON_CATEGORIES and doc.competencia:
            c_key = slug_key(doc.cliente_identificado or "Cliente Não Identificado")
            by_singleton_tuple[(c_key, doc.categoria.value, doc.competencia)].append(doc)

    for doc in valid_docs:
        tipos: list[TipoAlerta] = []
        messages: list[str] = []

        conflicts: list[str] = []
        if doc.sha256 and len(by_sha[doc.sha256]) > 1:
            conflicts.extend(
                other.arquivo_original
                for other in by_sha[doc.sha256]
                if other.doc_id != doc.doc_id
            )
        elif doc.extraction_mode == "text" and doc.text_hash and len(by_text_hash[doc.text_hash]) > 1:
            conflicts.extend(
                other.arquivo_original
                for other in by_text_hash[doc.text_hash]
                if other.doc_id != doc.doc_id
            )
        elif doc.categoria in SINGLETON_CATEGORIES and doc.competencia:
            c_key = slug_key(doc.cliente_identificado or "Cliente Não Identificado")
            tuple_key = (c_key, doc.categoria.value, doc.competencia)
            if len(by_singleton_tuple[tuple_key]) > 1:
                conflicts.extend(
                    other.arquivo_original
                    for other in by_singleton_tuple[tuple_key]
                    if other.doc_id != doc.doc_id
                )

        if conflicts:
            unique_conflicts = list(dict.fromkeys(conflicts))
            tipos.append("duplicidade")
            messages.append(
                f"Possível duplicidade com: {', '.join(unique_conflicts)}."
            )

        if doc.competencia and doc.competencia != batch.competencia_referencia:
            rel = _competencia_relation(doc.competencia, batch.competencia_referencia)
            tipos.append("competencia_divergente")
            messages.append(
                f"Competência {doc.competencia} diverge da referência {batch.competencia_referencia} ({rel})."
            )

        if tipos:
            doc.alerta = AlertaDocumentoAPI(
                ativo=True,
                tipos=tipos,
                mensagem=" ".join(messages),
            )

    checklists: list[ChecklistClienteResponse] = []
    mensagens: list[MensagemWhatsAppResponse] = []
    if preset and valid_docs:
        for _client_key, display_name, docs in group_valid_docs_by_client(valid_docs):
            itens: list[ChecklistItemResponse] = []
            pendencias: list[CategoriaDocumento] = []
            for cat in preset.categorias_obrigatorias:
                qty = sum(1 for d in docs if d.categoria == cat)
                if qty > 0:
                    itens.append(ChecklistItemResponse(categoria=cat, status="OK", quantidade=qty))
                else:
                    itens.append(ChecklistItemResponse(categoria=cat, status="Pendente", quantidade=0))
                    pendencias.append(cat)
            cl = ChecklistClienteResponse(
                cliente_identificado=display_name,
                itens=itens,
                pendencias=pendencias,
            )
            checklists.append(cl)
            if whatsapp_builder is not None:
                review_docs = [
                    doc
                    for doc in docs
                    if doc.status == DocumentStatus.NEEDS_REVIEW
                    or slug_key(doc.cliente_identificado or "")
                    == "cliente-nao-identificado"
                ]
                review_reasons: list[str] = []
                if any(
                    slug_key(doc.cliente_identificado or "")
                    == "cliente-nao-identificado"
                    for doc in review_docs
                ):
                    review_reasons.append("Cliente não identificado.")
                if any(
                    doc.confianca is None or doc.confianca < 80
                    for doc in review_docs
                ):
                    review_reasons.append("Confiança abaixo de 80%.")
                if any(doc.categoria is None for doc in review_docs):
                    review_reasons.append("Categoria ausente.")
                if any(
                    not COMPETENCIA_RE.match((doc.competencia or "").strip())
                    for doc in review_docs
                ):
                    review_reasons.append("Competência ausente ou inválida.")
                if any(
                    not doc.extension
                    or sanitize_filename_preserving_ext(
                        doc.nome_sugerido or "", doc.extension
                    )
                    is None
                    for doc in review_docs
                ):
                    review_reasons.append("Nome de arquivo ausente ou inválido.")
                mensagens.append(
                    MensagemWhatsAppResponse(
                        cliente_identificado=display_name,
                        mensagem=whatsapp_builder(
                            display_name,
                            batch.competencia_referencia,
                            cl,
                            docs,
                        ),
                        requer_revisao=bool(review_docs),
                        motivo_revisao=" ".join(review_reasons) or None,
                    )
                )

    pendencias_total = (
        sum(len(c.pendencias) for c in checklists)
        if valid_docs
        else (len(preset.categorias_obrigatorias) if preset else 0)
    )
    batch.checklists = checklists
    batch.mensagens_whatsapp = mensagens
    batch.metricas = MetricasBatchResponse(
        total_arquivos_processados=len(valid_docs) + len(error_docs),
        pendencias_encontradas=pendencias_total,
        tempo_economizado_minutos=len(valid_docs) * 2,
    )

    non_skipped = [d for d in batch.documentos if d.status != DocumentStatus.SKIPPED]
    done = [
        d
        for d in non_skipped
        if d.status not in (DocumentStatus.PENDING, DocumentStatus.PROCESSING)
    ]
    batch.progresso = ProgressoBatchResponse(total=len(non_skipped), concluidos=len(done))

    if len(done) < len(non_skipped):
        batch.status = BatchStatus.PROCESSING
    elif non_skipped and len(error_docs) == len(non_skipped):
        batch.status = BatchStatus.FAILED
    elif error_docs:
        batch.status = BatchStatus.COMPLETED_WITH_ERRORS
    else:
        batch.status = BatchStatus.COMPLETED

    batch.documentos.sort(key=lambda item: item.arquivo_original.lower())
    return batch
