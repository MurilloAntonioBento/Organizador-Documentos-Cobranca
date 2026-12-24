from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Callable

from app.config import Settings
from app.domain.presets import get_preset
from app.schemas import (
    BatchRecord,
    BatchStatus,
    CategoriaDocumento,
    ChecklistClienteResponse,
    ChecklistItemResponse,
    DocumentoRecord,
    DocumentStatus,
    MetricasBatchResponse,
    ProgressoBatchResponse,
)
from app.services.gemini_classifier import ClassifierError, DocumentClassifier
from app.services.pdf_extractor import PDFReadError, extract_pdf_content
from app.services.storage import BatchStore

logger = logging.getLogger("organizador.pipeline")


def _log_event(
    batch_id: str,
    doc_id: str,
    extraction_mode: str | None,
    latency_ms: int,
    status: str,
) -> None:
    logger.info(
        json.dumps(
            {
                "batch_id": batch_id,
                "doc_id": doc_id,
                "extraction_mode": extraction_mode,
                "latency_ms": latency_ms,
                "status": status,
            }
        )
    )


def basic_recompute_batch(batch: BatchRecord) -> BatchRecord:
    """Recomputo mínimo para S1; S3/S4 expandem com regras completas em domain/rules.py."""
    preset = get_preset(batch.preset_id)
    valid_docs = [
        d
        for d in batch.documentos
        if d.status in (DocumentStatus.CLASSIFIED, DocumentStatus.NEEDS_REVIEW)
    ]
    error_docs = [d for d in batch.documentos if d.status == DocumentStatus.ERROR]
    processados = len(valid_docs) + len(error_docs)

    checklists: list[ChecklistClienteResponse] = []
    if preset and valid_docs:
        grouped: dict[str, list[DocumentoRecord]] = {}
        for doc in valid_docs:
            key = doc.cliente_identificado or "Cliente Não Identificado"
            grouped.setdefault(key, []).append(doc)
        for cliente, docs in grouped.items():
            itens: list[ChecklistItemResponse] = []
            pendencias: list[CategoriaDocumento] = []
            for cat in preset.categorias_obrigatorias:
                qty = sum(1 for d in docs if d.categoria == cat)
                if qty > 0:
                    itens.append(ChecklistItemResponse(categoria=cat, status="OK", quantidade=qty))
                else:
                    itens.append(ChecklistItemResponse(categoria=cat, status="Pendente", quantidade=0))
                    pendencias.append(cat)
            checklists.append(
                ChecklistClienteResponse(
                    cliente_identificado=cliente,
                    itens=itens,
                    pendencias=pendencias,
                )
            )

    pendencias_total = (
        sum(len(c.pendencias) for c in checklists)
        if valid_docs
        else (len(preset.categorias_obrigatorias) if preset else 0)
    )
    batch.checklists = checklists
    batch.metricas = MetricasBatchResponse(
        total_arquivos_processados=processados,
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
    return batch


async def _process_single_doc(
    batch_id: str,
    doc: DocumentoRecord,
    competencia_referencia: str,
    settings: Settings,
    classifier: DocumentClassifier,
) -> DocumentoRecord:
    started = time.perf_counter()
    extraction_mode: str | None = None

    if not doc.stored_path:
        doc.status = DocumentStatus.ERROR
        doc.retryable = False
        doc.erro_motivo = "Arquivo temporário não encontrado."
        return doc

    path = Path(doc.stored_path)
    if not path.exists():
        doc.status = DocumentStatus.ERROR
        doc.retryable = False
        doc.erro_motivo = "Arquivo temporário indisponível."
        return doc

    try:
        if doc.extension.lower() == ".pdf":
            pdf_result = await asyncio.to_thread(
                extract_pdf_content,
                path,
                settings.min_pdf_text_chars,
                settings.max_pdf_text_chars,
            )
            extraction_mode = pdf_result.mode
            doc.extraction_mode = pdf_result.mode  # type: ignore[assignment]
            doc.text_hash = pdf_result.text_hash

            if pdf_result.mode == "text" and pdf_result.text is not None:
                classified = await classifier.classify_text(
                    filename=doc.arquivo_original,
                    text=pdf_result.text,
                    competencia_referencia=competencia_referencia,
                )
            else:
                raw_bytes = await asyncio.to_thread(path.read_bytes)
                classified = await classifier.classify_bytes(
                    filename=doc.arquivo_original,
                    data=raw_bytes,
                    mime_type="application/pdf",
                    competencia_referencia=competencia_referencia,
                )
        else:
            extraction_mode = "multimodal"
            doc.extraction_mode = "multimodal"
            raw_bytes = await asyncio.to_thread(path.read_bytes)
            mime_type = doc.mime_type or "application/octet-stream"
            classified = await classifier.classify_bytes(
                filename=doc.arquivo_original,
                data=raw_bytes,
                mime_type=mime_type,
                competencia_referencia=competencia_referencia,
            )

        doc.cliente_identificado = classified.cliente_identificado.strip()
        doc.categoria = classified.categoria
        doc.competencia = classified.competencia
        doc.nome_sugerido = classified.nome_sugerido.strip()
        doc.confianca = classified.confianca
        doc.justificativa = classified.justificativa.strip()
        doc.erro_motivo = None
        doc.retryable = False
        doc.status = (
            DocumentStatus.CLASSIFIED
            if classified.confianca >= 80
            else DocumentStatus.NEEDS_REVIEW
        )
    except PDFReadError as exc:
        doc.status = DocumentStatus.ERROR
        doc.retryable = exc.retryable
        doc.erro_motivo = exc.user_message
    except ClassifierError as exc:
        doc.status = DocumentStatus.ERROR
        doc.retryable = exc.retryable
        doc.erro_motivo = exc.user_message
    except Exception:
        doc.status = DocumentStatus.ERROR
        doc.retryable = True
        doc.erro_motivo = "Erro interno ao processar o documento."
    finally:
        latency_ms = int((time.perf_counter() - started) * 1000)
        _log_event(batch_id, doc.doc_id, extraction_mode, latency_ms, doc.status.value)

    return doc


async def run_batch_pipeline(
    batch_id: str,
    store: BatchStore,
    settings: Settings,
    classifier: DocumentClassifier,
    recompute_fn: Callable[[BatchRecord], BatchRecord] = basic_recompute_batch,
    only_doc_id: str | None = None,
) -> None:
    batch = await store.get_batch(batch_id)
    if batch is None:
        return

    targets = [
        doc
        for doc in batch.documentos
        if (only_doc_id is None and doc.status == DocumentStatus.PENDING)
        or (only_doc_id is not None and doc.doc_id == only_doc_id)
    ]
    if not targets:
        await store.update_batch(batch_id, recompute_fn)
        return

    semaphore = asyncio.Semaphore(max(1, settings.gemini_concurrency))

    async def worker(target: DocumentoRecord) -> None:
        async with semaphore:
            current = await store.get_batch(batch_id)
            if current is None:
                return

            def mark_processing(rec: BatchRecord) -> BatchRecord:
                for item in rec.documentos:
                    if item.doc_id == target.doc_id:
                        item.status = DocumentStatus.PROCESSING
                        break
                return rec

            updated = await store.update_batch(batch_id, mark_processing)
            if updated is None:
                return

            doc_copy = target.model_copy(deep=True)
            processed = await _process_single_doc(
                batch_id=batch_id,
                doc=doc_copy,
                competencia_referencia=updated.competencia_referencia,
                settings=settings,
                classifier=classifier,
            )

            def save_result(rec: BatchRecord) -> BatchRecord:
                for idx, item in enumerate(rec.documentos):
                    if item.doc_id == processed.doc_id:
                        rec.documentos[idx] = processed
                        break
                return recompute_fn(rec)

            await store.update_batch(batch_id, save_result)

    await asyncio.gather(*(worker(doc) for doc in targets))
    await store.update_batch(batch_id, recompute_fn)
