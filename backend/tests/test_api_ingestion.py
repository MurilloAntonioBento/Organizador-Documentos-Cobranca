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
            info.compress_type = zipfile.ZIP_DEFLATED
            if mode is not None:
                info.external_attr = mode << 16
            zf.writestr(info, data)
    return buf.getvalue()


def _multipart_pdf_body(pdf: bytes, boundary: str) -> bytes:
    return (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="files"; filename="bounded.pdf"\r\n'
        "Content-Type: application/pdf\r\n\r\n"
    ).encode() + pdf + (
        f"\r\n--{boundary}\r\n"
        'Content-Disposition: form-data; name="preset_id"\r\n\r\n'
        "simples_nacional\r\n"
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="competencia_referencia"\r\n\r\n'
        "2026-12\r\n"
        f"--{boundary}--\r\n"
    ).encode()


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


def test_SEC_03_ING_04_zip_blocks_zip_slip_windows_path_and_symlink(
    tmp_path: Path,
) -> None:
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


def test_SEC_03_upload_request_file_and_batch_byte_limits_at_and_over_boundary(
    tmp_path: Path,
) -> None:
    pdf = make_digital_pdf_bytes("Synthetic boundary test document for Company A December 2026.")
    boundary = "docflow-boundary"
    body = _multipart_pdf_body(pdf, boundary)
    content_type = {"content-type": f"multipart/form-data; boundary={boundary}"}

    exact_request_settings = make_settings(tmp_path / "request-exact")
    exact_request_settings.max_request_bytes = len(body)
    with TestClient(
        create_app(settings=exact_request_settings, classifier=FakeClassifier())
    ) as client:
        exact_request = client.post("/api/batches", content=body, headers=content_type)
        assert exact_request.status_code == 202

    over_request_settings = make_settings(tmp_path / "request-over")
    over_request_settings.max_request_bytes = len(body) - 1
    with TestClient(
        create_app(settings=over_request_settings, classifier=FakeClassifier())
    ) as client:
        over_request = client.post("/api/batches", content=body, headers=content_type)
        assert over_request.status_code == 413

    exact_file_settings = make_settings(tmp_path / "file-exact")
    exact_file_settings.max_file_bytes = len(pdf)
    with TestClient(
        create_app(settings=exact_file_settings, classifier=FakeClassifier())
    ) as client:
        exact_file = client.post(
            "/api/batches",
            files=[("files", ("bounded.pdf", pdf, "application/pdf"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert exact_file.status_code == 202

    over_file_settings = make_settings(tmp_path / "file-over")
    over_file_settings.max_file_bytes = len(pdf) - 1
    with TestClient(
        create_app(settings=over_file_settings, classifier=FakeClassifier())
    ) as client:
        over_file = client.post(
            "/api/batches",
            files=[("files", ("bounded.pdf", pdf, "application/pdf"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert over_file.status_code == 413

    second_pdf = make_digital_pdf_bytes("A distinct synthetic boundary test document for Company B.")
    combined_size = len(pdf) + len(second_pdf)
    exact_batch_settings = make_settings(tmp_path / "batch-exact")
    exact_batch_settings.max_batch_uncompressed_bytes = combined_size
    with TestClient(
        create_app(settings=exact_batch_settings, classifier=FakeClassifier())
    ) as client:
        exact_batch = client.post(
            "/api/batches",
            files=[
                ("files", ("first.pdf", pdf, "application/pdf")),
                ("files", ("second.pdf", second_pdf, "application/pdf")),
            ],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert exact_batch.status_code == 202

    over_batch_settings = make_settings(tmp_path / "batch-over")
    over_batch_settings.max_batch_uncompressed_bytes = combined_size - 1
    with TestClient(
        create_app(settings=over_batch_settings, classifier=FakeClassifier())
    ) as client:
        over_batch = client.post(
            "/api/batches",
            files=[
                ("files", ("first.pdf", pdf, "application/pdf")),
                ("files", ("second.pdf", second_pdf, "application/pdf")),
            ],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert over_batch.status_code == 413


def test_SEC_03_zip_bomb_and_entry_count_limits_at_and_over_boundary(
    tmp_path: Path,
) -> None:
    expanded_pdf = b"%PDF-1.4\n" + (b"Repeated synthetic content " * 12000)
    compressed_zip = _build_zip([("expanded.pdf", expanded_pdf, None)])
    assert len(compressed_zip) < len(expanded_pdf) // 10

    exact_bomb_settings = make_settings(tmp_path / "zip-exact")
    exact_bomb_settings.max_batch_uncompressed_bytes = len(expanded_pdf)
    exact_bomb_settings.max_file_bytes = len(expanded_pdf)
    with TestClient(
        create_app(settings=exact_bomb_settings, classifier=FakeClassifier())
    ) as client:
        exact_bomb = client.post(
            "/api/batches",
            files=[("files", ("compressed.zip", compressed_zip, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert exact_bomb.status_code == 202

    over_bomb_settings = make_settings(tmp_path / "zip-over")
    over_bomb_settings.max_batch_uncompressed_bytes = len(expanded_pdf) - 1
    with TestClient(
        create_app(settings=over_bomb_settings, classifier=FakeClassifier())
    ) as client:
        over_bomb = client.post(
            "/api/batches",
            files=[("files", ("compressed.zip", compressed_zip, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert over_bomb.status_code == 413

    over_zip_file_settings = make_settings(tmp_path / "zip-file-over")
    over_zip_file_settings.max_batch_uncompressed_bytes = len(expanded_pdf)
    over_zip_file_settings.max_file_bytes = len(expanded_pdf) - 1
    with TestClient(
        create_app(settings=over_zip_file_settings, classifier=FakeClassifier())
    ) as client:
        over_zip_file = client.post(
            "/api/batches",
            files=[("files", ("compressed.zip", compressed_zip, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert over_zip_file.status_code == 413

    pdf = make_digital_pdf_bytes("Synthetic entry boundary content for Company A.")
    exact_entry_settings = make_settings(tmp_path / "entry-exact")
    exact_entry_settings.max_files_per_batch = 2
    exact_entry_settings.max_zip_raw_entries = 2
    exact_entry_zip = _build_zip([("a.pdf", pdf, None), ("b.pdf", pdf + b" ", None)])
    with TestClient(
        create_app(settings=exact_entry_settings, classifier=FakeClassifier())
    ) as client:
        exact_entries = client.post(
            "/api/batches",
            files=[("files", ("two.zip", exact_entry_zip, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert exact_entries.status_code == 202

    over_entry_settings = make_settings(tmp_path / "entry-over")
    over_entry_settings.max_files_per_batch = 2
    over_entry_settings.max_zip_raw_entries = 2
    over_entry_zip = _build_zip(
        [("a.pdf", pdf, None), ("b.pdf", pdf + b" ", None), ("c.pdf", pdf + b"  ", None)]
    )
    with TestClient(
        create_app(settings=over_entry_settings, classifier=FakeClassifier())
    ) as client:
        over_entries = client.post(
            "/api/batches",
            files=[("files", ("three.zip", over_entry_zip, "application/zip"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert over_entries.status_code == 413
