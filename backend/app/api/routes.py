from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile

from app.config import Settings
from app.domain.presets import get_preset, list_presets
from app.schemas import (
    BatchRecord,
    BatchResponse,
    BatchStatus,
    HealthResponse,
    MetricasBatchResponse,
    PresetChecklist,
    ProgressoBatchResponse,
)
from app.services.gemini_classifier import DocumentClassifier, GeminiClassifier
from app.services.ingestion import IngestionError, ingest_uploads
from app.services.pipeline import run_batch_pipeline
from app.services.storage import BatchStore

router = APIRouter(prefix="/api")

COMPETENCIA_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_batch_store(request: Request) -> BatchStore:
    return request.app.state.store


def get_classifier(request: Request) -> DocumentClassifier:
    override = getattr(request.app.state, "classifier", None)
    if override is not None:
        return override
    settings: Settings = request.app.state.settings
    return GeminiClassifier(
        api_key=settings.gemini_api_key.get_secret_value(),
        model=settings.gemini_model,
        timeout_seconds=settings.gemini_timeout_seconds,
        max_retries=settings.gemini_max_retries,
    )


def normalize_phone(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    digits = re.sub(r"\D+", "", raw)
    if not digits:
        return None
    if not (10 <= len(digits) <= 15):
        raise HTTPException(
            status_code=422,
            detail="Telefone WhatsApp inválido. Informe entre 10 e 15 dígitos com DDI/DDD.",
        )
    return digits


@router.get("/health", response_model=HealthResponse)
async def health(settings: Settings = Depends(get_app_settings)) -> HealthResponse:
    return HealthResponse(status="ok", gemini_configured=settings.gemini_configured)


@router.get("/presets", response_model=list[PresetChecklist])
async def presets() -> list[PresetChecklist]:
    return list_presets()


@router.post("/batches", response_model=BatchResponse, status_code=202)
async def create_batch(
    request: Request,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    preset_id: str = Form(...),
    competencia_referencia: str = Form(...),
    telefone_whatsapp: Optional[str] = Form(default=None),
    settings: Settings = Depends(get_app_settings),
    store: BatchStore = Depends(get_batch_store),
    classifier: DocumentClassifier = Depends(get_classifier),
) -> BatchResponse:
    if not settings.gemini_configured:
        raise HTTPException(
            status_code=503,
            detail="Chave GEMINI_API_KEY não configurada no servidor.",
        )

    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > settings.max_request_bytes:
        raise HTTPException(
            status_code=413,
            detail="Envio excede o limite total de 120 MB brutos.",
        )

    if get_preset(preset_id) is None:
        raise HTTPException(status_code=422, detail="Preset de checklist inválido.")

    if not COMPETENCIA_RE.match(competencia_referencia.strip()):
        raise HTTPException(
            status_code=422,
            detail="Competência de referência inválida. Use o formato YYYY-MM.",
        )

    normalized_phone = normalize_phone(telefone_whatsapp)

    try:
        result = await ingest_uploads(files=files, base_dir=store.base_dir, settings=settings)
    except IngestionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    now = datetime.now(timezone.utc)
    non_skipped = sum(1 for d in result.documentos if d.status.value != "skipped")
    batch = BatchRecord(
        batch_id=result.batch_id,
        status=BatchStatus.PROCESSING,
        preset_id=preset_id,
        competencia_referencia=competencia_referencia.strip(),
        telefone_whatsapp=normalized_phone,
        progresso=ProgressoBatchResponse(total=non_skipped, concluidos=0),
        metricas=MetricasBatchResponse(),
        documentos=result.documentos,
        checklists=[],
        mensagens_whatsapp=[],
        created_at=now,
        expires_at=now + timedelta(seconds=settings.batch_ttl_seconds),
        batch_dir=str(result.batch_dir),
    )
    await store.create_batch(batch)

    background_tasks.add_task(
        run_batch_pipeline,
        batch_id=batch.batch_id,
        store=store,
        settings=settings,
        classifier=classifier,
    )
    return batch.to_response()


@router.get("/batches/{batch_id}", response_model=BatchResponse)
async def get_batch(
    batch_id: str,
    store: BatchStore = Depends(get_batch_store),
) -> BatchResponse:
    batch = await store.get_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Lote não encontrado ou expirado.")
    return batch.to_response()
