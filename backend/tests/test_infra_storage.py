from __future__ import annotations

import asyncio
import json
import shutil
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.storage import PROMPT_VERSION
from tests.conftest import FakeClassifier, make_digital_pdf_bytes, make_settings


def _upload_batch(client: TestClient, pdf: bytes) -> str:
    response = client.post(
        "/api/batches",
        files=[("files", ("synthetic.pdf", pdf, "application/pdf"))],
        data={"preset_id": "simples_nacional", "competencia_referencia": "2026-12"},
    )
    assert response.status_code == 202
    return response.json()["batch_id"]


def test_INFRA_02_sqlite_persists_batches_documents_and_presets_after_restart(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    pdf = make_digital_pdf_bytes("Synthetic invoice issued in December 2026.")
    app = create_app(settings=settings, classifier=FakeClassifier())
    with TestClient(app) as client:
        batch_id = _upload_batch(client, pdf)
        first_response = client.get(f"/api/batches/{batch_id}")
        assert first_response.status_code == 200
        first_batch = first_response.json()

    restarted_app = create_app(settings=settings, classifier=FakeClassifier())
    with TestClient(restarted_app) as client:
        persisted = client.get(f"/api/batches/{batch_id}")
        presets = client.get("/api/presets")

    assert persisted.status_code == 200
    assert persisted.json()["documentos"] == first_batch["documentos"]
    assert {preset["preset_id"] for preset in presets.json()} == {
        "simples_nacional",
        "lucro_presumido",
        "bpo_financeiro",
    }
    with sqlite3.connect(settings.sqlite_db_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        indexes = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
    assert {"batches", "documents", "presets", "classification_cache"} <= tables
    assert {"idx_documents_batch_id", "idx_documents_cache_key"} <= indexes
    assert journal_mode.lower() == "wal"
    store_connection = app.state.store._connect()
    try:
        assert store_connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert store_connection.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    finally:
        store_connection.close()


def test_INFRA_03_io_failure_keeps_deleting_and_retry_removes_batch(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    settings = make_settings(tmp_path)
    app = create_app(settings=settings, classifier=FakeClassifier())
    pdf = make_digital_pdf_bytes("Synthetic invoice for deletion retry.")
    with TestClient(app) as client:
        batch_id = _upload_batch(client, pdf)
        batch_dir = settings.temp_storage_dir / batch_id
        held_dir = tmp_path / "held-batch"
        batch_dir.rename(held_dir)
        batch_dir.write_text("not a directory", encoding="utf-8")

        with pytest.raises(NotADirectoryError):
            asyncio.run(app.state.store.delete_batch(batch_id))

        with sqlite3.connect(settings.sqlite_db_path) as connection:
            status = connection.execute(
                "SELECT status FROM batches WHERE batch_id = ?", (batch_id,)
            ).fetchone()[0]
        assert status == "deleting"
        event = json.loads(caplog.records[-1].message)
        assert event == {
            "event": "batch_delete_disk_failed",
            "error_type": "NotADirectoryError",
        }
        batch_dir.unlink()

        assert asyncio.run(app.state.store.delete_batch(batch_id)) is True
        assert not batch_dir.exists()
        assert client.get(f"/api/batches/{batch_id}").status_code == 404

    shutil.rmtree(held_dir)


def test_INFRA_03_startup_reconciles_batch_left_in_deleting_state(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    app = create_app(settings=settings, classifier=FakeClassifier())
    pdf = make_digital_pdf_bytes("Synthetic invoice for startup reconciliation.")
    with TestClient(app) as client:
        batch_id = _upload_batch(client, pdf)
        batch_dir = settings.temp_storage_dir / batch_id
        with sqlite3.connect(settings.sqlite_db_path) as connection:
            connection.execute(
                "UPDATE batches SET status = 'deleting' WHERE batch_id = ?",
                (batch_id,),
            )

    restarted_app = create_app(settings=settings, classifier=FakeClassifier())
    with TestClient(restarted_app) as client:
        assert not batch_dir.exists()
        assert client.get(f"/api/batches/{batch_id}").status_code == 404

    with sqlite3.connect(settings.sqlite_db_path) as connection:
        assert connection.execute(
            "SELECT 1 FROM batches WHERE batch_id = ?", (batch_id,)
        ).fetchone() is None


def test_INFRA_03_delete_preserves_composite_cache_key_referenced_by_active_batch(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    app = create_app(settings=settings, classifier=FakeClassifier())
    pdf = make_digital_pdf_bytes("Synthetic invoice sharing a cache key.")
    with TestClient(app) as client:
        first_batch_id = _upload_batch(client, pdf)
        second_batch_id = _upload_batch(client, pdf)

    with sqlite3.connect(settings.sqlite_db_path) as connection:
        cache_key = connection.execute(
            "SELECT cache_key FROM documents WHERE batch_id = ?",
            (first_batch_id,),
        ).fetchone()[0]
        assert cache_key
        assert connection.execute(
            "SELECT cache_key FROM documents WHERE batch_id = ?",
            (second_batch_id,),
        ).fetchone()[0] == cache_key
        connection.execute(
            """
            INSERT OR REPLACE INTO classification_cache (
                cache_key, sha256, competencia_referencia, extension,
                model_id, prompt_version, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cache_key,
                "synthetic-sha256",
                "2026-12",
                ".pdf",
                "gemini-3.5-flash-lite",
                PROMPT_VERSION,
                "{}",
                "2026-12-29T00:00:00+00:00",
            ),
        )

    assert asyncio.run(app.state.store.delete_batch(first_batch_id)) is True
    with sqlite3.connect(settings.sqlite_db_path) as connection:
        assert connection.execute(
            "SELECT 1 FROM classification_cache WHERE cache_key = ?", (cache_key,)
        ).fetchone() is not None
        assert connection.execute(
            "SELECT 1 FROM documents WHERE batch_id = ? AND cache_key = ?",
            (second_batch_id, cache_key),
        ).fetchone() is not None
