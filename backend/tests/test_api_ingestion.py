from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from app.schemas import CategoriaDocumento, DocumentoClassificado
from tests.conftest import FakeClassifier, make_digital_pdf_bytes, make_settings


def test_ING_01_PROC_01_PROC_03_upload_digital_pdf_creates_batch_and_classifies_text(
    tmp_path: Path,
) -> None:
    classifier = FakeClassifier()
    app = create_app(settings=make_settings(tmp_path), classifier=classifier)
    pdf = make_digital_pdf_bytes(
        "DANFE Nota Fiscal Eletronica numero 000123 emitida para Padaria Sol LTDA em dezembro de 2026."
    )

    with TestClient(app) as client:
        create_resp = client.post(
            "/api/batches",
            files=[("files", ("nota_dezembro.pdf", pdf, "application/pdf"))],
            data={
                "preset_id": "simples_nacional",
                "competencia_referencia": "2026-12",
            },
        )
        assert create_resp.status_code == 202
        created = create_resp.json()
        parsed_uuid = uuid.UUID(created["batch_id"])
        assert parsed_uuid.version == 4
        assert (tmp_path / "batches" / created["batch_id"]).exists()

        get_resp = client.get(f"/api/batches/{created['batch_id']}")
        assert get_resp.status_code == 200
        batch = get_resp.json()
        assert batch["status"] == "completed"
        assert len(batch["documentos"]) == 1
        doc = batch["documentos"][0]
        assert doc["extraction_mode"] == "text"
        assert doc["status"] == "classified"
        assert doc["cliente_identificado"] == "Padaria Sol LTDA"
        assert doc["categoria"] == CategoriaDocumento.NOTA_FISCAL.value
        assert doc["competencia"] == "2026-12"
        assert doc["nome_sugerido"] == "2026-12_PadariaSolLTDA_NotaFiscal.pdf"
        assert doc["confianca"] == 95
        assert len(doc["justificativa"]) <= 200
        assert classifier.calls[0]["mode"] == "text"


def test_PROC_03_schema_rejects_invalid_competencia_category_and_confidence() -> None:
    with pytest.raises(ValidationError):
        DocumentoClassificado(
            cliente_identificado="Cliente A",
            categoria="Invalida",  # type: ignore[arg-type]
            competencia="2026-12",
            nome_sugerido="2026-12_ClienteA_Outros.pdf",
            confianca=90,
            justificativa="Teste.",
        )

    with pytest.raises(ValidationError):
        DocumentoClassificado(
            cliente_identificado="Cliente A",
            categoria=CategoriaDocumento.BOLETO,
            competencia="2026-13",
            nome_sugerido="2026-12_ClienteA_Boleto.pdf",
            confianca=90,
            justificativa="Teste.",
        )

    with pytest.raises(ValidationError):
        DocumentoClassificado(
            cliente_identificado="Cliente A",
            categoria=CategoriaDocumento.BOLETO,
            competencia="2026-12",
            nome_sugerido="2026-12_ClienteA_Boleto.pdf",
            confianca=101,
            justificativa="Teste.",
        )
