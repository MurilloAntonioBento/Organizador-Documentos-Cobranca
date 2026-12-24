from __future__ import annotations

import io
import stat
import uuid
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from app.schemas import CategoriaDocumento, DocumentoClassificado
from tests.conftest import FakeClassifier, make_digital_pdf_bytes, make_settings

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 32


def _build_zip(entries: list[tuple[str, bytes, int | None]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data, mode in entries:
            info = zipfile.ZipInfo(name)
            if mode is not None:
                info.external_attr = mode << 16
            zf.writestr(info, data)
    return buf.getvalue()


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


def test_ING_02_ING_03_zip_extracts_valid_skips_unsupported_nested_and_ignores_os_junk(
    tmp_path: Path,
) -> None:
    classifier = FakeClassifier()
    app = create_app(settings=make_settings(tmp_path), classifier=classifier)
    pdf = make_digital_pdf_bytes(
        "Nota Fiscal Eletronica numero 12345 emitida para Padaria Sol LTDA em dezembro 2026."
    )
    nested_zip = _build_zip([("inner.pdf", pdf, None)])
    archive = _build_zip(
        [
            ("cliente_a/nota.pdf", pdf, None),
            ("cliente_a/comprovante.jpg", JPEG_BYTES, None),
            ("cliente_a/planilha.xlsx", b"fake-xlsx", None),
            ("cliente_a/falso.pdf", b"not-a-real-pdf", None),
            ("cliente_a/aninhado.zip", nested_zip, None),
            ("__MACOSX/cliente_a/._nota.pdf", b"junk", None),
            ("cliente_a/.DS_Store", b"junk", None),
            ("Thumbs.db", b"junk", None),
        ]
    )

    with TestClient(app) as client:
        resp = client.post(
            "/api/batches",
            files=[("files", ("lote.zip", archive, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp.status_code == 202
        batch = client.get(f"/api/batches/{resp.json()['batch_id']}").json()
        by_name = {d["arquivo_original"]: d for d in batch["documentos"]}

        assert "__MACOSX/cliente_a/._nota.pdf" not in by_name
        assert "cliente_a/.DS_Store" not in by_name
        assert "Thumbs.db" not in by_name
        assert by_name["cliente_a/nota.pdf"]["status"] == "classified"
        assert by_name["cliente_a/comprovante.jpg"]["status"] == "classified"
        assert by_name["cliente_a/planilha.xlsx"]["status"] == "skipped"
        assert by_name["cliente_a/falso.pdf"]["status"] == "skipped"
        assert by_name["cliente_a/aninhado.zip"]["status"] == "skipped"


def test_ING_04_zip_blocks_zip_slip_windows_path_and_symlink(tmp_path: Path) -> None:
    classifier = FakeClassifier()
    app = create_app(settings=make_settings(tmp_path), classifier=classifier)
    pdf = make_digital_pdf_bytes(
        "Nota Fiscal Eletronica numero 99999 emitida para Padaria Sol LTDA em dezembro 2026."
    )
    archive = _build_zip(
        [
            ("ok/nota.pdf", pdf, None),
            ("../escape.pdf", pdf, None),
            ("C:\\Windows\\evil.pdf", pdf, None),
            ("ok/link.pdf", b"/etc/passwd", stat.S_IFLNK | 0o777),
        ]
    )

    with TestClient(app) as client:
        resp = client.post(
            "/api/batches",
            files=[("files", ("seguranca.zip", archive, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp.status_code == 202
        batch = client.get(f"/api/batches/{resp.json()['batch_id']}").json()
        by_name = {d["arquivo_original"]: d for d in batch["documentos"]}
        assert by_name["ok/nota.pdf"]["status"] == "classified"
        assert by_name["../escape.pdf"]["status"] == "skipped"
        assert by_name["ok/link.pdf"]["status"] == "skipped"
        assert not (tmp_path / "escape.pdf").exists()


def test_ING_05_enforces_max_files_and_max_zip_raw_entries(tmp_path: Path) -> None:
    classifier = FakeClassifier()
    settings = make_settings(tmp_path)
    settings.max_files_per_batch = 2
    app = create_app(settings=settings, classifier=classifier)
    pdf = make_digital_pdf_bytes(
        "Nota Fiscal Eletronica numero 11111 emitida para Padaria Sol LTDA em dezembro 2026."
    )
    too_many = _build_zip(
        [("a.pdf", pdf, None), ("b.pdf", pdf, None), ("c.pdf", pdf, None)]
    )

    with TestClient(app) as client:
        resp = client.post(
            "/api/batches",
            files=[("files", ("muitos.zip", too_many, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp.status_code == 413
        assert classifier.calls == []

    settings2 = make_settings(tmp_path / "raw")
    settings2.max_zip_raw_entries = 2
    app2 = create_app(settings=settings2, classifier=classifier)
    with TestClient(app2) as client:
        resp = client.post(
            "/api/batches",
            files=[("files", ("muitas_entradas.zip", too_many, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp.status_code == 413
        assert classifier.calls == []


def test_ING_06_rejects_corrupt_zip_and_batch_without_valid_files(tmp_path: Path) -> None:
    app = create_app(settings=make_settings(tmp_path), classifier=FakeClassifier())
    with TestClient(app) as client:
        resp_corrupt = client.post(
            "/api/batches",
            files=[("files", ("quebrado.zip", b"not-a-zip", "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp_corrupt.status_code == 400

        resp_invalid = client.post(
            "/api/batches",
            files=[("files", ("planilha.xlsx", b"abc", "application/octet-stream"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp_invalid.status_code == 400
