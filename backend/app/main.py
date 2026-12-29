from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router as api_router
from app.config import Settings, get_settings
from app.services.gemini_classifier import DocumentClassifier
from app.services.storage import BatchStore
from app.services.telemetry import Telemetry


def create_app(
    settings: Settings | None = None,
    classifier: DocumentClassifier | None = None,
) -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    app_settings = settings or get_settings()
    store = BatchStore(
        base_dir=app_settings.temp_storage_dir,
        ttl_seconds=app_settings.batch_ttl_seconds,
        sqlite_db_path=app_settings.sqlite_db_path,
        model_id=app_settings.gemini_model,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await store.purge_expired()
        yield

    app = FastAPI(
        title="Organizador Inteligente de Documentos e Cobrança",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.store = store
    app.state.telemetry = Telemetry()
    app.state.classifier = classifier
    configured_rate_limit_secret = app_settings.rate_limit_secret.get_secret_value()
    app.state.rate_limit_secret = (
        configured_rate_limit_secret.encode("utf-8")
        if configured_rate_limit_secret
        else secrets.token_bytes(32)
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, _exc: RequestValidationError):
        # Mensagem estática para nunca ecoar input sensível (SEC-01 / N1).
        return JSONResponse(
            status_code=422,
            content={"detail": "Parâmetros inválidos na requisição."},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, _exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"detail": "Erro interno no servidor."},
        )

    app.include_router(api_router)
    return app


app = create_app()
