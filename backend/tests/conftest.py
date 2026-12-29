from __future__ import annotations

import re
from pathlib import Path

import pymupdf
from pydantic import SecretStr

from app.config import Settings
from app.schemas import CategoriaDocumento, DocumentoClassificado


import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Exibe IDs de requisito no formato FEAT-01 na saída verbose do pytest."""
    outcome = yield
    report = outcome.get_result()
    if "::test_" in report.nodeid:
        prefix, name = report.nodeid.split("::", 1)
        formatted = re.sub(r"([A-Z]{2,})_(\d{2})", r"\1-\2", name)
        report.nodeid = f"{prefix}::{formatted}"


def make_settings(tmp_path: Path, api_key: str = "test-gemini-key") -> Settings:
    return Settings(
        _env_file=None,
        gemini_api_key=SecretStr(api_key),
        gemini_model="gemini-3.5-flash-lite",
        cors_origins="http://localhost:5173",
        temp_storage_dir=tmp_path / "batches",
        sqlite_db_path=tmp_path / "docflow.db",
        batch_ttl_seconds=86400,
    )


def make_digital_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


class FakeClassifier:
    def __init__(self, result: DocumentoClassificado | None = None) -> None:
        self.calls: list[dict] = []
        self.result = result or DocumentoClassificado(
            cliente_identificado="Padaria Sol LTDA",
            categoria=CategoriaDocumento.NOTA_FISCAL,
            competencia="2026-12",
            nome_sugerido="2026-12_PadariaSolLTDA_NotaFiscal.pdf",
            confianca=95,
            justificativa="DANFE emitida para Padaria Sol LTDA em dezembro/2026.",
        )

    def _result_for_filename(self, filename: str) -> DocumentoClassificado:
        extension = Path(filename).suffix
        if (
            extension
            and Path(self.result.nome_sugerido).suffix.lower() != extension.lower()
        ):
            return self.result.model_copy(
                update={
                    "nome_sugerido": (
                        f"{Path(self.result.nome_sugerido).stem}{extension}"
                    )
                }
            )
        return self.result

    async def classify_text(
        self,
        filename: str,
        text: str,
        competencia_referencia: str,
    ) -> DocumentoClassificado:
        self.calls.append(
            {
                "mode": "text",
                "filename": filename,
                "text": text,
                "competencia_referencia": competencia_referencia,
            }
        )
        return self._result_for_filename(filename)

    async def classify_bytes(
        self,
        filename: str,
        data: bytes,
        mime_type: str,
        competencia_referencia: str,
    ) -> DocumentoClassificado:
        self.calls.append(
            {
                "mode": "multimodal",
                "filename": filename,
                "size": len(data),
                "mime_type": mime_type,
                "competencia_referencia": competencia_referencia,
            }
        )
        return self._result_for_filename(filename)
