from __future__ import annotations

import asyncio
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

from app.main import create_app
from app.schemas import CategoriaDocumento, DocumentoClassificado
from app.services.gemini_classifier import ClassifierError
from tests.conftest import make_digital_pdf_bytes, make_settings

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _make_blank_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


class DynamicClassifier:
    def __init__(self, max_concurrency_tracker: dict[str, int] | None = None) -> None:
        self.calls: list[dict] = []
        self._active = 0
        self._tracker = max_concurrency_tracker

    async def classify_text(self, filename: str, text: str, competencia_referencia: str) -> DocumentoClassificado:
        self.calls.append({"mode": "text", "filename": filename})
        return await self._respond(filename, competencia_referencia)

    async def classify_bytes(
        self, filename: str, data: bytes, mime_type: str, competencia_referencia: str
    ) -> DocumentoClassificado:
        self.calls.append({"mode": "multimodal", "filename": filename, "mime_type": mime_type})
        return await self._respond(filename, competencia_referencia)

    async def _respond(self, filename: str, competencia_referencia: str) -> DocumentoClassificado:
        self._active += 1
        if self._tracker is not None:
            self._tracker["max"] = max(self._tracker["max"], self._active)
        try:
            await asyncio.sleep(0.02)
            if "fail" in filename:
                raise ClassifierError("Serviço da API Gemini temporariamente indisponível.", retryable=True)
            confianca = 68 if "low" in filename else 92
            comp = "2026-11" if "prev" in filename else competencia_referencia
            return DocumentoClassificado(
                cliente_identificado="Empresa Alfa LTDA",
                categoria=CategoriaDocumento.COMPROVANTE,
                competencia=comp,
                nome_sugerido=f"{comp}_EmpresaAlfa_Comprovante{Path(filename).suffix}",
                confianca=confianca,
                justificativa="Classificação automática de teste.",
            )
        finally:
            self._active -= 1


def test_PROC_02_PROC_04_PROC_05_PROC_08_multimodal_confidence_partial_error_and_concurrency(
    tmp_path: Path,
) -> None:
    tracker = {"max": 0}
    classifier = DynamicClassifier(max_concurrency_tracker=tracker)
    app = create_app(settings=make_settings(tmp_path), classifier=classifier)

    digital_pdf = make_digital_pdf_bytes(
        "Nota Fiscal de servico prestado para Empresa Alfa LTDA competencia dezembro 2026."
    )
    scanned_pdf = _make_blank_pdf_bytes()

    with TestClient(app) as client:
        resp = client.post(
            "/api/batches",
            files=[
                ("files", ("z_low_comp.png", PNG_BYTES, "image/png")),
                ("files", ("a_scan.pdf", scanned_pdf, "application/pdf")),
                ("files", ("b_prev.pdf", digital_pdf, "application/pdf")),
                ("files", ("c_fail.pdf", digital_pdf, "application/pdf")),
                ("files", ("d_ok.pdf", digital_pdf, "application/pdf")),
            ],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp.status_code == 202
        batch = client.get(f"/api/batches/{resp.json()['batch_id']}").json()
        assert batch["status"] == "completed_with_errors"
        assert tracker["max"] <= 3

        docs = batch["documentos"]
        assert [d["arquivo_original"] for d in docs] == sorted(d["arquivo_original"] for d in docs)
        by_name = {d["arquivo_original"]: d for d in docs}

        assert by_name["z_low_comp.png"]["extraction_mode"] == "multimodal"
        assert by_name["z_low_comp.png"]["status"] == "needs_review"
        assert by_name["a_scan.pdf"]["extraction_mode"] == "multimodal"
        assert by_name["a_scan.pdf"]["status"] == "classified"
        assert by_name["b_prev.pdf"]["extraction_mode"] == "text"
        assert by_name["b_prev.pdf"]["alerta"]["ativo"] is True
        assert "competencia_divergente" in by_name["b_prev.pdf"]["alerta"]["tipos"]
        assert by_name["c_fail.pdf"]["status"] == "error"
        assert by_name["c_fail.pdf"]["retryable"] is True
        assert by_name["c_fail.pdf"]["categoria"] is None
        assert by_name["d_ok.pdf"]["status"] == "classified"
