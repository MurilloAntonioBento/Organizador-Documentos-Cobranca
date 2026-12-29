from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any, Callable

from app.config import Settings
from app.domain.rules import recompute_batch, should_require_review
from app.schemas import (
    BatchRecord,
    DocumentoClassificado,
    DocumentoRecord,
    DocumentStatus,
)
from app.services.gemini_classifier import (
    ClassificationResult,
    ClassifierError,
    DocumentClassifier,
)
from app.services.pdf_extractor import PDFReadError, extract_pdf_content
from app.services.storage import (
    PROMPT_VERSION,
    BatchStore,
    classification_cache_key,
)
from app.services.telemetry import LOG_EVENT_FIELDS, Telemetry

logger = logging.getLogger("organizador.pipeline")


def _log_event(
    batch_id: str,
    doc_id: str,
    route: str,
    result: ClassificationResult | None,
    classifier_error: ClassifierError | None,
    cache_hit: bool,
    status: str,
    duration_ms: int,
    telemetry: Telemetry | None,
) -> None:
    event: dict[str, Any] = {
        "batch_id": batch_id,
        "file_id": doc_id,
        "route": route,
        "model_used": (
            result.model_used
            if result
            else classifier_error.model_used if classifier_error else None
        ),
        "fallback_triggered": (
            result.fallback_triggered
            if result
            else classifier_error.fallback_triggered if classifier_error else False
        ),
        "attempt_count": (
            result.attempt_count
            if result
            else classifier_error.attempt_count if classifier_error else 0
        ),
        "cache_hit": cache_hit,
        "tokens_in": (
            0 if cache_hit else result.tokens_in if result is not None else None
        ),
        "tokens_out": (
            0 if cache_hit else result.tokens_out if result is not None else None
        ),
        "status": status,
        "duration_ms": duration_ms,
    }
    if set(event) != LOG_EVENT_FIELDS:
        raise RuntimeError("Structured log event exceeded the technical allowlist.")
    logger.info(json.dumps(event, sort_keys=True))
    if telemetry is not None:
        telemetry.record(event)


def _unwrap_result(
    result: ClassificationResult | DocumentoClassificado,
    model_id: str,
) -> ClassificationResult:
    if isinstance(result, ClassificationResult):
        return result
    if isinstance(result, DocumentoClassificado):
        return ClassificationResult(data=result, model_used=model_id)
    raise TypeError("Classifier returned an unsupported result type.")


def _cached_result(payload: dict[str, Any]) -> ClassificationResult:
    tokens_in = payload.get("tokens_in")
    tokens_out = payload.get("tokens_out")
    return ClassificationResult(
        data=DocumentoClassificado.model_validate(payload["data"]),
        model_used=str(payload["model_used"]),
        attempt_count=int(payload.get("attempt_count", 1)),
        fallback_triggered=bool(payload.get("fallback_triggered", False)),
        tokens_in=tokens_in if isinstance(tokens_in, int) else None,
        tokens_out=tokens_out if isinstance(tokens_out, int) else None,
    )


async def _process_single_doc(
    batch_id: str,
    doc: DocumentoRecord,
    competencia_referencia: str,
    settings: Settings,
    classifier: DocumentClassifier,
    store: BatchStore,
    telemetry: Telemetry | None = None,
) -> DocumentoRecord:
    started = time.perf_counter()
    route = "text" if doc.extension.lower() == ".pdf" else "vision"
    result: ClassificationResult | None = None
    classifier_error: ClassifierError | None = None
    cache_hit = False

    try:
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

        cache_key = None
        if doc.sha256:
            cache_key = classification_cache_key(
                file_sha256=doc.sha256,
                competencia_referencia=competencia_referencia,
                extension=doc.extension,
                model_id=settings.gemini_model,
                prompt_version=PROMPT_VERSION,
            )
            doc.cache_key = cache_key

        pdf_result = None
        if doc.extension.lower() == ".pdf":
            pdf_result = await asyncio.to_thread(
                extract_pdf_content,
                path,
                settings.min_pdf_text_chars,
                settings.max_pdf_text_chars,
                settings.max_pdf_pages,
            )
            doc.extraction_mode = pdf_result.mode  # type: ignore[assignment]
            doc.text_hash = pdf_result.text_hash
            route = "text" if pdf_result.mode == "text" else "vision"
        else:
            doc.extraction_mode = "multimodal"

        cached = (
            await store.get_classification_cache(cache_key)
            if cache_key is not None
            else None
        )
        if cached is not None:
            result = _cached_result(cached)
            cache_hit = True
        elif route == "text" and pdf_result is not None and pdf_result.text is not None:
            result = _unwrap_result(
                await classifier.classify_text(
                    filename=doc.arquivo_original,
                    text=pdf_result.text,
                    competencia_referencia=competencia_referencia,
                ),
                settings.gemini_model,
            )
        else:
            raw_bytes = await asyncio.to_thread(path.read_bytes)
            mime_type = doc.mime_type or "application/octet-stream"
            result = _unwrap_result(
                await classifier.classify_bytes(
                    filename=doc.arquivo_original,
                    data=raw_bytes,
                    mime_type=mime_type,
                    competencia_referencia=competencia_referencia,
                ),
                settings.gemini_model,
            )

        if result is None:
            raise RuntimeError("Classification result was not produced.")

        if not cache_hit and cache_key is not None and doc.sha256:
            await store.save_classification_cache(
                cache_key=cache_key,
                sha256=doc.sha256,
                competencia_referencia=competencia_referencia,
                extension=doc.extension,
                model_id=settings.gemini_model,
                result={
                    "data": result.data.model_dump(mode="json"),
                    "model_used": result.model_used,
                    "attempt_count": result.attempt_count,
                    "fallback_triggered": result.fallback_triggered,
                    "tokens_in": result.tokens_in,
                    "tokens_out": result.tokens_out,
                },
            )

        doc.cliente_identificado = result.data.cliente_identificado.strip()
        doc.categoria = result.data.categoria
        doc.competencia = result.data.competencia
        doc.nome_sugerido = result.data.nome_sugerido.strip()
        doc.confianca = result.data.confianca
        doc.justificativa = result.data.justificativa.strip()
        doc.erro_motivo = None
        doc.retryable = False
        doc.status = (
            DocumentStatus.NEEDS_REVIEW
            if should_require_review(doc)
            else DocumentStatus.CLASSIFIED
        )
    except PDFReadError as exc:
        doc.status = DocumentStatus.ERROR
        doc.retryable = exc.retryable
        doc.erro_motivo = exc.user_message
    except ClassifierError as exc:
        classifier_error = exc
        doc.status = DocumentStatus.ERROR
        doc.retryable = exc.retryable
        doc.erro_motivo = exc.user_message
    except Exception:
        doc.status = DocumentStatus.ERROR
        doc.retryable = True
        doc.erro_motivo = "Erro interno ao processar o documento."
    finally:
        duration_ms = int((time.perf_counter() - started) * 1000)
        _log_event(
            batch_id,
            doc.doc_id,
            route,
            result,
            classifier_error,
            cache_hit,
            doc.status.value,
            duration_ms,
            telemetry,
        )

    return doc


async def run_batch_pipeline(
    batch_id: str,
    store: BatchStore,
    settings: Settings,
    classifier: DocumentClassifier,
    recompute_fn: Callable[[BatchRecord], BatchRecord] = recompute_batch,
    only_doc_id: str | None = None,
    telemetry: Telemetry | None = None,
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
                store=store,
                telemetry=telemetry,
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
