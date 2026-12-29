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


def _make_pdf_with_pages(page_count: int, *, include_text: bool) -> bytes:
    doc = pymupdf.open()
    for page_number in range(page_count):
        page = doc.new_page()
        if include_text:
            page.insert_text(
                (72, 72),
                f"Documento fiscal da Empresa Alfa pagina {page_number} competencia dezembro de 2026.",
            )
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


class UnknownClientClassifier:
    def __init__(self, confidence: int) -> None:
        self.confidence = confidence

    async def classify_text(
        self, filename: str, text: str, competencia_referencia: str
    ) -> DocumentoClassificado:
        return self._response(competencia_referencia)

    async def classify_bytes(
        self, filename: str, data: bytes, mime_type: str, competencia_referencia: str
    ) -> DocumentoClassificado:
        return self._response(competencia_referencia)

    def _response(self, competencia_referencia: str) -> DocumentoClassificado:
        return DocumentoClassificado(
            cliente_identificado="Cliente Não Identificado",
            categoria=CategoriaDocumento.COMPROVANTE,
            competencia=competencia_referencia,
            nome_sugerido=f"{competencia_referencia}_Cliente_Comprovante.pdf",
            confianca=self.confidence,
            justificativa="Cliente não identificado no documento.",
        )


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


def test_BUG_01_unknown_client_is_never_classified_or_silently_released(
    tmp_path: Path,
) -> None:
    app = create_app(
        settings=make_settings(tmp_path),
        classifier=UnknownClientClassifier(confidence=99),
    )
    pdf = make_digital_pdf_bytes("Documento sem nome do cliente.")

    with TestClient(app) as client:
        response = client.post(
            "/api/batches",
            files=[("files", ("unknown.pdf", pdf, "application/pdf"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        batch = client.get(f"/api/batches/{response.json()['batch_id']}").json()

    assert batch["documentos"][0]["status"] == "needs_review"
    assert batch["mensagens_whatsapp"][0]["requer_revisao"] is True
    assert batch["mensagens_whatsapp"][0]["motivo_revisao"] == (
        "Cliente não identificado."
    )


def test_BUG_03_valid_manual_review_releases_low_confidence_whatsapp(
    tmp_path: Path,
) -> None:
    app = create_app(
        settings=make_settings(tmp_path),
        classifier=UnknownClientClassifier(confidence=61),
    )
    pdf = make_digital_pdf_bytes("Documento sem nome do cliente.")

    with TestClient(app) as client:
        response = client.post(
            "/api/batches",
            files=[("files", ("unknown.pdf", pdf, "application/pdf"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        batch_id = response.json()["batch_id"]
        batch = client.get(f"/api/batches/{batch_id}").json()
        doc_id = batch["documentos"][0]["doc_id"]
        assert batch["documentos"][0]["status"] == "needs_review"

        partial = client.patch(
            f"/api/batches/{batch_id}/documents/{doc_id}",
            json={"categoria": "Nota Fiscal"},
        ).json()
        assert partial["documentos"][0]["status"] == "needs_review"
        assert partial["mensagens_whatsapp"][0]["requer_revisao"] is True

        corrected = client.patch(
            f"/api/batches/{batch_id}/documents/{doc_id}",
            json={
                "cliente_identificado": "Empresa Alfa LTDA",
                "categoria": "Comprovante",
                "competencia": "2026-12",
            },
        ).json()

    assert corrected["documentos"][0]["confianca"] == 61
    assert corrected["documentos"][0]["status"] == "classified"
    assert corrected["mensagens_whatsapp"][0]["requer_revisao"] is False


def test_SEC_03_pdf_page_limit_precedes_text_and_vision_routing(tmp_path: Path) -> None:
    classifier = DynamicClassifier()
    settings = make_settings(tmp_path)
    settings.max_pdf_pages = 20
    app = create_app(settings=settings, classifier=classifier)
    pdfs = [
        ("text_at_limit.pdf", _make_pdf_with_pages(20, include_text=True)),
        ("text_over_limit.pdf", _make_pdf_with_pages(21, include_text=True)),
        ("vision_at_limit.pdf", _make_pdf_with_pages(20, include_text=False)),
        ("vision_over_limit.pdf", _make_pdf_with_pages(21, include_text=False)),
    ]

    with TestClient(app) as client:
        response = client.post(
            "/api/batches",
            files=[
                ("files", (name, data, "application/pdf"))
                for name, data in pdfs
            ],
            data={
                "preset_id": "simples_nacional",
                "competencia_referencia": "2026-12",
            },
        )
        assert response.status_code == 202
        batch = client.get(f"/api/batches/{response.json()['batch_id']}").json()

    documents = {doc["arquivo_original"]: doc for doc in batch["documentos"]}
    assert documents["text_at_limit.pdf"]["status"] == "classified"
    assert documents["text_at_limit.pdf"]["extraction_mode"] == "text"
    assert documents["vision_at_limit.pdf"]["status"] == "classified"
    assert documents["vision_at_limit.pdf"]["extraction_mode"] == "multimodal"
    for name in ("text_over_limit.pdf", "vision_over_limit.pdf"):
        assert documents[name]["status"] == "error"
        assert documents[name]["retryable"] is False
        assert documents[name]["erro_motivo"] == (
            "PDF excede o limite máximo de 20 páginas."
        )
    assert {call["filename"] for call in classifier.calls} == {
        "text_at_limit.pdf",
        "vision_at_limit.pdf",
    }
