from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, cast

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse

from app.config import Settings
from app.domain.presets import get_preset, list_presets
from app.domain.rules import VALID_STATUSES, recompute_batch
from app.domain.sanitizer import (
    sanitize_client_name,
    sanitize_filename_preserving_ext,
    sanitize_phone,
    slug_key,
)
from app.schemas import (
    BatchRecord,
    BatchResponse,
    BatchStatus,
    DocumentStatus,
    HealthResponse,
    MetricasBatchResponse,
    PresetChecklist,
    ProgressoBatchResponse,
    UpdateDocumentoRequest,
)
from app.services.gemini_classifier import DocumentClassifier, GeminiClassifier
from app.services.ingestion import IngestionError, ingest_uploads
from app.services.pipeline import run_batch_pipeline
from app.services.storage import BatchStore
from app.services.telemetry import Telemetry
from app.services.zip_exporter import build_organized_zip

router = APIRouter(prefix="/api")

COMPETENCIA_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def get_app_settings(request: Request) -> Settings:
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise RuntimeError("App settings are not initialized.")
    return settings


def get_batch_store(request: Request) -> BatchStore:
    store = request.app.state.store
    if not isinstance(store, BatchStore):
        raise RuntimeError("Batch store is not initialized.")
    return store


def get_classifier(request: Request) -> DocumentClassifier:
    override = getattr(request.app.state, "classifier", None)
    if override is not None:
        return cast(DocumentClassifier, override)
    settings: Settings = request.app.state.settings
    return GeminiClassifier(
        api_key=settings.gemini_api_key.get_secret_value(),
        model=settings.gemini_model,
        fallback_models=settings.gemini_fallback_models,
        timeout_seconds=settings.gemini_timeout_seconds,
        max_retries=settings.gemini_max_retries,
    )


def normalize_phone(raw: Optional[str]) -> Optional[str]:
    digits = sanitize_phone(raw)
    if digits is None:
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


@router.get("/telemetry")
async def telemetry(request: Request) -> dict:
    metrics = request.app.state.telemetry
    if not isinstance(metrics, Telemetry):
        raise RuntimeError("Telemetry is not initialized.")
    return metrics.snapshot()


def _client_ip(request: Request, trust_proxy_headers: bool) -> str:
    if trust_proxy_headers:
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            first_ip = forwarded_for.split(",", maxsplit=1)[0].strip()
            if first_ip:
                return first_ip
    return request.client.host if request.client is not None else "unknown"


def _load_demo_batch(base_dir: Path, settings: Settings) -> BatchRecord:
    fixture_dir = Path(__file__).resolve().parents[2] / "fixtures" / "demo"
    payload = json.loads((fixture_dir / "batch.json").read_text(encoding="utf-8"))
    batch_id = str(uuid.uuid4())
    batch_dir = base_dir / batch_id
    batch_dir.mkdir(parents=True, exist_ok=False)

    fixture_file = fixture_dir / "nota_ficticia.pdf"
    stored_file = batch_dir / fixture_file.name
    shutil.copyfile(fixture_file, stored_file)
    document = payload["documentos"][0]
    document.update(
        {
            "sha256": hashlib.sha256(stored_file.read_bytes()).hexdigest(),
            "stored_path": str(stored_file),
        }
    )
    now = datetime.now(timezone.utc)
    payload.update(
        {
            "batch_id": batch_id,
            "created_at": now.isoformat(),
            "expires_at": (
                now + timedelta(seconds=settings.batch_ttl_seconds)
            ).isoformat(),
            "batch_dir": str(batch_dir),
        }
    )
    return BatchRecord.model_validate(payload)


@router.post("/batches/demo", response_model=BatchResponse)
async def create_demo_batch(
    settings: Settings = Depends(get_app_settings),
    store: BatchStore = Depends(get_batch_store),
) -> BatchResponse:
    batch = await asyncio.to_thread(_load_demo_batch, store.base_dir, settings)
    await store.create_batch(batch)
    return batch.to_response()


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

    utc_date = datetime.now(timezone.utc).date().isoformat()
    rate_limit_secret: bytes = request.app.state.rate_limit_secret
    if not await store.consume_daily_upload(
        client_ip=_client_ip(request, settings.trust_proxy_headers),
        secret=rate_limit_secret,
        daily_limit=settings.daily_upload_limit_per_ip,
        day_utc=utc_date,
    ):
        raise HTTPException(
            status_code=429,
            detail=(
                "Limite diário de envios atingido para este IP. "
                "Tente novamente amanhã ou use o lote de exemplo."
            ),
        )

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
        telemetry=request.app.state.telemetry,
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


@router.patch("/batches/{batch_id}/documents/{doc_id}", response_model=BatchResponse)
async def update_documento(
    batch_id: str,
    doc_id: str,
    payload: UpdateDocumentoRequest,
    store: BatchStore = Depends(get_batch_store),
) -> BatchResponse:
    if (
        payload.nome_sugerido is None
        and payload.categoria is None
        and payload.cliente_identificado is None
        and payload.competencia is None
    ):
        raise HTTPException(status_code=422, detail="Informe ao menos um campo para edição.")

    batch = await store.get_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Lote não encontrado ou expirado.")
    if batch.status == BatchStatus.PROCESSING:
        raise HTTPException(status_code=409, detail="Aguarde o término do processamento para editar.")

    target = next((d for d in batch.documentos if d.doc_id == doc_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Documento não encontrado no lote.")
    if target.status not in VALID_STATUSES:
        raise HTTPException(
            status_code=409,
            detail="Somente documentos classificados podem ser editados.",
        )

    cleaned_name: Optional[str] = None
    if payload.nome_sugerido is not None:
        cleaned_name = sanitize_filename_preserving_ext(payload.nome_sugerido, target.extension)
        if cleaned_name is None:
            raise HTTPException(
                status_code=422,
                detail="Nome sugerido inválido. Mantenha a extensão original e não use separadores de caminho.",
            )

    cleaned_client: Optional[str] = None
    if payload.cliente_identificado is not None:
        cleaned_client = sanitize_client_name(payload.cliente_identificado)
        if cleaned_client is None:
            raise HTTPException(
                status_code=422,
                detail="Nome do cliente inválido.",
            )

    cleaned_comp: Optional[str] = None
    if payload.competencia is not None:
        candidate = payload.competencia.strip()
        if not COMPETENCIA_RE.match(candidate):
            raise HTTPException(
                status_code=422,
                detail="Competência inválida. Use o formato YYYY-MM.",
            )
        cleaned_comp = candidate

    def apply_edit(rec: BatchRecord) -> BatchRecord:
        for item in rec.documentos:
            if item.doc_id == doc_id:
                if cleaned_name is not None:
                    item.nome_sugerido = cleaned_name
                if payload.categoria is not None:
                    item.categoria = payload.categoria
                if cleaned_client is not None:
                    item.cliente_identificado = cleaned_client
                if cleaned_comp is not None:
                    item.competencia = cleaned_comp
                if item.status == DocumentStatus.NEEDS_REVIEW:
                    client_name = (item.cliente_identificado or "").strip()
                    if (
                        client_name
                        and slug_key(client_name) != "cliente-nao-identificado"
                        and item.categoria is not None
                        and COMPETENCIA_RE.match((item.competencia or "").strip())
                    ):
                        item.status = DocumentStatus.CLASSIFIED
                break
        return recompute_batch(rec)

    updated = await store.update_batch(batch_id, apply_edit)
    if updated is None:
        raise HTTPException(status_code=404, detail="Lote não encontrado ou expirado.")
    return updated.to_response()


@router.post("/batches/{batch_id}/documents/{doc_id}/retry", response_model=BatchResponse, status_code=202)
async def retry_documento(
    batch_id: str,
    doc_id: str,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_app_settings),
    store: BatchStore = Depends(get_batch_store),
    classifier: DocumentClassifier = Depends(get_classifier),
) -> BatchResponse:
    batch = await store.get_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Lote não encontrado ou expirado.")
    if batch.status == BatchStatus.PROCESSING:
        raise HTTPException(status_code=409, detail="O lote já está em processamento.")

    target = next((d for d in batch.documentos if d.doc_id == doc_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Documento não encontrado no lote.")
    if target.status != DocumentStatus.ERROR or not target.retryable:
        raise HTTPException(
            status_code=409,
            detail="Este documento não é elegível para reprocessamento.",
        )

    def mark_for_retry(rec: BatchRecord) -> BatchRecord:
        for item in rec.documentos:
            if item.doc_id == doc_id:
                item.status = DocumentStatus.PENDING
                item.erro_motivo = None
                break
        return recompute_batch(rec)

    updated = await store.update_batch(batch_id, mark_for_retry)
    if updated is None:
        raise HTTPException(status_code=404, detail="Lote não encontrado ou expirado.")

    background_tasks.add_task(
        run_batch_pipeline,
        batch_id=batch_id,
        store=store,
        settings=settings,
        classifier=classifier,
        only_doc_id=doc_id,
    )
    return updated.to_response()


@router.get("/batches/{batch_id}/download")
async def download_batch_zip(
    batch_id: str,
    store: BatchStore = Depends(get_batch_store),
) -> StreamingResponse:
    batch = await store.get_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Lote não encontrado ou expirado.")
    if batch.status == BatchStatus.PROCESSING:
        raise HTTPException(
            status_code=409,
            detail="Aguarde o término do processamento para baixar o .zip.",
        )

    valid_count = sum(1 for d in batch.documentos if d.status in VALID_STATUSES)
    if valid_count == 0:
        raise HTTPException(
            status_code=409,
            detail="Nenhum documento válido disponível para exportação.",
        )

    zip_bytes = build_organized_zip(batch)
    filename = f"documentos_organizados_{batch.competencia_referencia}.zip"
    return StreamingResponse(
        iter([zip_bytes]),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/batches/{batch_id}", status_code=204)
async def delete_batch(
    batch_id: str,
    store: BatchStore = Depends(get_batch_store),
) -> Response:
    deleted = await store.delete_batch(batch_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Lote não encontrado ou expirado.")
    return Response(status_code=204)
