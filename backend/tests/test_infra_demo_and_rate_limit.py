from __future__ import annotations

import asyncio
import hashlib
import hmac
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.main import create_app
from tests.conftest import FakeClassifier, make_digital_pdf_bytes, make_settings


def _upload(client: TestClient, pdf: bytes, headers: dict[str, str] | None = None):
    return client.post(
        "/api/batches",
        files=[("files", ("synthetic.pdf", pdf, "application/pdf"))],
        data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
        headers=headers,
    )


def test_INFRA_05_demo_works_without_api_key_or_gemini_classifier(
    tmp_path: Path, monkeypatch
) -> None:
    class ForbiddenGeminiClassifier:
        def __init__(self, *args, **kwargs):
            raise AssertionError("GeminiClassifier must not be constructed by the demo")

        async def classify_text(self, *args, **kwargs):
            raise AssertionError("GeminiClassifier must not be called by the demo")

        async def classify_bytes(self, *args, **kwargs):
            raise AssertionError("GeminiClassifier must not be called by the demo")

    monkeypatch.setattr(
        "app.api.routes.GeminiClassifier", ForbiddenGeminiClassifier
    )
    settings = make_settings(tmp_path, api_key="")
    app = create_app(settings=settings)

    with TestClient(app) as client:
        response = client.post("/api/batches/demo")

    assert response.status_code == 200
    batch = response.json()
    assert batch["status"] == "completed"
    assert batch["competencia_referencia"] == "2026-01"
    assert batch["documentos"][0]["cliente_identificado"] == (
        "Empresa Fictícia Aurora Ltda"
    )
    assert batch["documentos"][0]["categoria"] == "Nota Fiscal"
    assert (settings.temp_storage_dir / batch["batch_id"] / "nota_ficticia.pdf").is_file()


def test_INFRA_06_daily_limit_returns_429_and_demo_does_not_consume_quota(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    settings.daily_upload_limit_per_ip = 1
    settings.rate_limit_secret = SecretStr("test-only-rate-secret")
    first_app = create_app(settings=settings, classifier=FakeClassifier())
    pdf = make_digital_pdf_bytes("Synthetic invoice used only for the rate-limit test.")

    with TestClient(first_app) as client:
        first = _upload(client, pdf)

    restarted_app = create_app(settings=settings, classifier=FakeClassifier())
    with TestClient(restarted_app) as client:
        second = _upload(client, pdf)
        demo = client.post("/api/batches/demo")

    assert first.status_code == 202
    assert second.status_code == 429
    assert second.json() == {
        "detail": (
            "Limite diário de envios atingido para este IP. "
            "Tente novamente amanhã ou use o lote de exemplo."
        )
    }
    assert demo.status_code == 200
    with sqlite3.connect(settings.sqlite_db_path) as connection:
        rows = connection.execute(
            "SELECT count FROM rate_limits"
        ).fetchall()
    assert rows == [(1,)]


def test_INFRA_06_hmac_hash_uses_utc_date_and_proxy_only_when_trusted(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    settings.daily_upload_limit_per_ip = 5
    settings.rate_limit_secret = SecretStr("test-only-rate-secret")
    app = create_app(settings=settings, classifier=FakeClassifier())
    pdf = make_digital_pdf_bytes("Synthetic invoice for IP hashing test.")
    headers = {"X-Forwarded-For": "192.0.2.10, 203.0.113.20"}
    utc_date = datetime.now(timezone.utc).date().isoformat()
    secret = b"test-only-rate-secret"

    with TestClient(app) as client:
        default_proxy = _upload(client, pdf, headers=headers)
        default_hash = hmac.new(
            secret,
            f"{utc_date}:testclient".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        with sqlite3.connect(settings.sqlite_db_path) as connection:
            row = connection.execute(
                "SELECT ip_hash, day_utc, count FROM rate_limits"
            ).fetchone()
        assert default_proxy.status_code == 202
        assert row == (default_hash, utc_date, 1)

        settings.trust_proxy_headers = True
        trusted_proxy = _upload(client, pdf, headers=headers)

    trusted_hash = hmac.new(
        secret,
        f"{utc_date}:192.0.2.10".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    assert trusted_proxy.status_code == 202
    with sqlite3.connect(settings.sqlite_db_path) as connection:
        hashes = {
            row[0] for row in connection.execute("SELECT ip_hash FROM rate_limits")
        }
    assert hashes == {default_hash, trusted_hash}
    assert "testclient" not in hashes
    assert "192.0.2.10" not in hashes


def test_INFRA_06_startup_and_ttl_sweep_purge_previous_utc_days(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    previous_day = (
        datetime.now(timezone.utc).date() - timedelta(days=1)
    ).isoformat()
    with sqlite3.connect(settings.sqlite_db_path) as connection:
        connection.execute(
            """
            CREATE TABLE rate_limits (
                ip_hash TEXT NOT NULL,
                day_utc TEXT NOT NULL,
                count INTEGER NOT NULL,
                PRIMARY KEY (ip_hash, day_utc)
            )
            """
        )
        connection.execute(
            "INSERT INTO rate_limits VALUES (?, ?, ?)",
            ("old-startup-hash", previous_day, 4),
        )

    app = create_app(settings=settings)
    with TestClient(app):
        with sqlite3.connect(settings.sqlite_db_path) as connection:
            assert connection.execute(
                "SELECT 1 FROM rate_limits WHERE ip_hash = ?",
                ("old-startup-hash",),
            ).fetchone() is None
            connection.execute(
                "INSERT INTO rate_limits VALUES (?, ?, ?)",
                ("old-sweep-hash", previous_day, 2),
            )

        asyncio.run(app.state.store.purge_expired())

    with sqlite3.connect(settings.sqlite_db_path) as connection:
        assert connection.execute(
            "SELECT 1 FROM rate_limits WHERE ip_hash = ?",
            ("old-sweep-hash",),
        ).fetchone() is None


def test_INFRA_06_zero_daily_limit_disables_upload_limiting(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    settings.daily_upload_limit_per_ip = 0
    app = create_app(settings=settings, classifier=FakeClassifier())
    pdf = make_digital_pdf_bytes("Synthetic invoice with rate limit disabled.")

    with TestClient(app) as client:
        first = _upload(client, pdf)
        second = _upload(client, pdf)

    assert first.status_code == 202
    assert second.status_code == 202
    with sqlite3.connect(settings.sqlite_db_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM rate_limits").fetchone()[0] == 0
