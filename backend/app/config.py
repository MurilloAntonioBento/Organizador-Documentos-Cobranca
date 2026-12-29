from __future__ import annotations

import tempfile
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_models: list[str] = ["gemini-2.5-flash-lite", "gemini-2.0-flash"]
    cors_origins: str = "http://localhost:5173"
    temp_storage_dir: Path = Path(tempfile.gettempdir()) / "organizador_batches"
    sqlite_db_path: Path = Path(tempfile.gettempdir()) / "organizador_batches" / "docflow.db"
    batch_ttl_seconds: int = 86400
    daily_upload_limit_per_ip: int = Field(default=10, ge=0)
    rate_limit_secret: SecretStr = SecretStr("")
    trust_proxy_headers: bool = False

    max_request_bytes: int = 120 * 1024 * 1024
    max_file_bytes: int = 20 * 1024 * 1024
    max_batch_uncompressed_bytes: int = 100 * 1024 * 1024
    max_zip_raw_entries: int = 200
    max_files_per_batch: int = 50
    max_pdf_pages: int = 20

    min_pdf_text_chars: int = 50
    max_pdf_text_chars: int = 25000
    gemini_concurrency: int = 3
    gemini_timeout_seconds: float = 30.0
    gemini_max_retries: int = 2

    @field_validator("cors_origins")
    @classmethod
    def normalize_cors(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [item.strip() for item in self.cors_origins.split(",") if item.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.get_secret_value().strip())


def get_settings() -> Settings:
    return Settings()
