from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.schemas import CategoriaDocumento
from tests.conftest import FakeClassifier, make_digital_pdf_bytes, make_settings


def test_SEC_01_health_hides_api_key_and_reports_configuration(tmp_path: Path) -> None:
    app_no_key = create_app(settings=make_settings(tmp_path / "a", api_key=""))
    with TestClient(app_no_key) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok", "gemini_configured": False}

    secret = "SUPER-SECRET-API-KEY-12345"
    app_with_key = create_app(settings=make_settings(tmp_path / "b", api_key=secret))
    with TestClient(app_with_key) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok", "gemini_configured": True}
        assert secret not in resp.text


def test_SEC_01_create_batch_returns_503_when_api_key_missing(tmp_path: Path) -> None:
    app = create_app(settings=make_settings(tmp_path, api_key=""))
    pdf = make_digital_pdf_bytes(
        "Nota Fiscal Eletronica Padaria Sol LTDA emitida em 12/2026 valor total R$ 1500,00."
    )
    with TestClient(app) as client:
        resp = client.post(
            "/api/batches",
            files=[("files", ("nf.pdf", pdf, "application/pdf"))],
            data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        )
        assert resp.status_code == 503
        assert "GEMINI_API_KEY" in resp.json()["detail"]


def test_SEC_01_cors_rejects_disallowed_origin(tmp_path: Path) -> None:
    app = create_app(settings=make_settings(tmp_path, api_key="test-key"))
    with TestClient(app) as client:
        resp = client.options(
            "/api/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp.headers.get("access-control-allow-origin") != "https://evil.example.com"
        assert resp.headers.get("access-control-allow-origin") != "*"


def test_SEC_04_whatsapp_messages_are_data_only_and_no_send_endpoint_exists(
    tmp_path: Path,
) -> None:
    app = create_app(settings=make_settings(tmp_path), classifier=FakeClassifier())
    pdf = make_digital_pdf_bytes(
        "Synthetic invoice for Padaria Sol LTDA in December 2026."
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/batches",
            files=[("files", ("invoice.pdf", pdf, "application/pdf"))],
            data={
                "preset_id": "simples_nacional",
                "competencia_referencia": "2026-12",
            },
        )
        batch_id = response.json()["batch_id"]
        batch = client.get(f"/api/batches/{batch_id}").json()
        paths = app.openapi()["paths"]

    assert response.status_code == 202
    assert batch["mensagens_whatsapp"]
    assert "wa.me" not in str(batch["mensagens_whatsapp"])
    assert not any(
        "whatsapp" in path.lower() or "send" in path.lower()
        for path in paths
    )


def test_CHK_01_presets_endpoint_returns_configured_presets(tmp_path: Path) -> None:
    app = create_app(settings=make_settings(tmp_path))
    with TestClient(app) as client:
        resp = client.get("/api/presets")
        assert resp.status_code == 200
        data = resp.json()
        by_id = {item["preset_id"]: item for item in data}
        assert set(by_id.keys()) == {"simples_nacional", "lucro_presumido", "bpo_financeiro"}
        assert by_id["simples_nacional"]["nome"] == "Simples Nacional"
        assert by_id["simples_nacional"]["categorias_obrigatorias"] == [
            CategoriaDocumento.NOTA_FISCAL.value,
            CategoriaDocumento.EXTRATO.value,
            CategoriaDocumento.COMPROVANTE.value,
        ]
        assert by_id["lucro_presumido"]["categorias_obrigatorias"] == [
            CategoriaDocumento.NOTA_FISCAL.value,
            CategoriaDocumento.EXTRATO.value,
            CategoriaDocumento.COMPROVANTE.value,
            CategoriaDocumento.BOLETO.value,
        ]
        assert by_id["bpo_financeiro"]["categorias_obrigatorias"] == [
            CategoriaDocumento.EXTRATO.value,
            CategoriaDocumento.COMPROVANTE.value,
            CategoriaDocumento.BOLETO.value,
        ]
