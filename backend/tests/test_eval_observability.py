from __future__ import annotations

import json
import pytest
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.services.storage import PROMPT_VERSION, classification_cache_key
from app.services.telemetry import LOG_EVENT_FIELDS, Telemetry
from tests.conftest import FakeClassifier, make_digital_pdf_bytes, make_settings


def _upload(client: TestClient, pdf: bytes, competencia: str = "2026-12") -> str:
    response = client.post(
        "/api/batches",
        files=[("files", ("synthetic.pdf", pdf, "application/pdf"))],
        data={
            "preset_id": "simples_nacional",
            "competencia_referencia": competencia,
        },
    )
    assert response.status_code == 202
    return response.json()["batch_id"]


def test_EVAL_04_pipeline_emits_one_allowlisted_json_event_without_pii(
    tmp_path: Path,
    caplog,
) -> None:
    classifier = FakeClassifier()
    app = create_app(settings=make_settings(tmp_path), classifier=classifier)
    caplog.set_level("INFO", logger="organizador.pipeline")

    with TestClient(app) as client:
        batch_id = _upload(
            client,
            make_digital_pdf_bytes(
                "SYNTHETIC_RAW_TEXT_NEVER_LOG with enough document content to use the text route."
            ),
        )
        events = [
            json.loads(record.message)
            for record in caplog.records
            if record.name == "organizador.pipeline"
        ]
        telemetry = client.get("/api/telemetry").json()

    assert len(events) == 1
    assert set(events[0]) == LOG_EVENT_FIELDS
    assert events[0]["batch_id"] == batch_id
    assert events[0]["file_id"] == "d1"
    assert events[0]["route"] == "text"
    assert events[0]["status"] == "classified"
    assert "Padaria Sol LTDA" not in json.dumps(events[0])
    assert "SYNTHETIC_RAW_TEXT_NEVER_LOG" not in json.dumps(events[0])
    assert telemetry["documents"] == 1
    assert telemetry["by_route"]["text"]["documents"] == 1


def test_SEC_05_pipeline_logs_neither_raw_pdf_text_nor_classification_pii(
    tmp_path: Path,
    caplog,
) -> None:
    from app.schemas import CategoriaDocumento, DocumentoClassificado

    raw_pdf_marker = "RAW_PDF_TEXT_PRIVATE_MARKER"
    client_marker = "SYNTHETIC_CLIENT_PII_MARKER"
    classifier = FakeClassifier(
        result=DocumentoClassificado(
            cliente_identificado=client_marker,
            categoria=CategoriaDocumento.NOTA_FISCAL,
            competencia="2026-12",
            nome_sugerido="2026-12_Client_NF.pdf",
            confianca=95,
            justificativa="SYNTHETIC_JUSTIFICATION_PRIVATE_MARKER",
        )
    )
    app = create_app(settings=make_settings(tmp_path), classifier=classifier)
    caplog.set_level("INFO", logger="organizador.pipeline")

    with TestClient(app) as client:
        _upload(
            client,
            make_digital_pdf_bytes(
                f"{raw_pdf_marker} followed by synthetic document data."
            ),
        )
        events = [
            record.message
            for record in caplog.records
            if record.name == "organizador.pipeline"
        ]

    assert len(events) == 1
    assert raw_pdf_marker not in events[0]
    assert client_marker not in events[0]
    assert "SYNTHETIC_JUSTIFICATION_PRIVATE_MARKER" not in events[0]


def test_EVAL_05_telemetry_aggregates_latency_tokens_cost_and_rates() -> None:
    telemetry = Telemetry(
        input_usd_per_million_tokens=1.0,
        output_usd_per_million_tokens=2.0,
    )
    base = {
        "batch_id": "batch",
        "file_id": "doc",
        "route": "text",
        "model_used": "test-model",
        "attempt_count": 1,
        "status": "classified",
    }
    telemetry.record(
        {
            **base,
            "fallback_triggered": False,
            "cache_hit": False,
            "tokens_in": 100,
            "tokens_out": 20,
            "duration_ms": 10,
        }
    )
    telemetry.record(
        {
            **base,
            "fallback_triggered": True,
            "cache_hit": True,
            "tokens_in": 300,
            "tokens_out": 40,
            "duration_ms": 20,
        }
    )

    metrics = telemetry.snapshot()["by_route"]["text"]
    assert metrics["latency_p50_ms"] == 10
    assert metrics["latency_p95_ms"] == 20
    assert metrics["tokens_in"] == 400
    assert metrics["tokens_out"] == 60
    assert metrics["estimated_cost_usd_per_document"] == 0.00026
    assert metrics["estimated_cost_usd_per_1000_documents"] == pytest.approx(0.26)
    assert metrics["fallback_rate"] == 0.5
    assert metrics["cache_hit_rate"] == 0.5


def test_EVAL_05_cost_is_pending_without_explicit_pricing() -> None:
    telemetry = Telemetry()
    telemetry.record(
        {
            "batch_id": "batch",
            "file_id": "doc",
            "route": "vision",
            "model_used": "test-model",
            "fallback_triggered": False,
            "attempt_count": 1,
            "cache_hit": False,
            "tokens_in": 10,
            "tokens_out": 2,
            "status": "classified",
            "duration_ms": 5,
        }
    )

    metrics = telemetry.snapshot()["by_route"]["vision"]
    assert metrics["estimated_cost_usd_per_document"] is None
    assert metrics["estimated_cost_usd_per_1000_documents"] is None
    assert metrics["cost_status"] == "[PENDING EXECUTION]"


def test_EVAL_06_cache_hit_avoids_classifier_call_and_survives_batch_delete(
    tmp_path: Path,
    caplog,
) -> None:
    settings = make_settings(tmp_path)
    classifier = FakeClassifier()
    app = create_app(settings=settings, classifier=classifier)
    caplog.set_level("INFO", logger="organizador.pipeline")
    pdf = make_digital_pdf_bytes("Synthetic identical file for cache reuse.")

    with TestClient(app) as client:
        first_batch = _upload(client, pdf)
        assert len(classifier.calls) == 1
        second_batch = _upload(client, pdf)
        assert len(classifier.calls) == 1
        second_document = client.get(f"/api/batches/{second_batch}").json()["documentos"][0]
        events = [
            json.loads(record.message)
            for record in caplog.records
            if record.name == "organizador.pipeline"
        ]
        assert events[-1]["cache_hit"] is True
        assert second_document["status"] == "classified"

        with sqlite3.connect(settings.sqlite_db_path) as connection:
            cache_key = connection.execute(
                "SELECT cache_key FROM documents WHERE batch_id = ?",
                (second_batch,),
            ).fetchone()[0]
            assert cache_key
            assert connection.execute(
                "SELECT COUNT(*) FROM classification_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()[0] == 1
        assert client.delete(f"/api/batches/{first_batch}").status_code == 204

    with sqlite3.connect(settings.sqlite_db_path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM classification_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM documents WHERE batch_id = ? AND cache_key = ?",
            (second_batch, cache_key),
        ).fetchone()[0] == 1


def test_EVAL_06_composite_cache_key_misses_for_each_versioned_input() -> None:
    base = classification_cache_key(
        "a" * 64, "2026-12", ".pdf", "model-a", PROMPT_VERSION
    )
    assert classification_cache_key(
        "a" * 64, "2026-12", ".PDF", "model-a", PROMPT_VERSION
    ) == base
    assert classification_cache_key(
        "a" * 64, "2026-11", ".pdf", "model-a", PROMPT_VERSION
    ) != base
    assert classification_cache_key(
        "a" * 64, "2026-12", ".png", "model-a", PROMPT_VERSION
    ) != base
    assert classification_cache_key(
        "a" * 64, "2026-12", ".pdf", "model-b", PROMPT_VERSION
    ) != base
    assert classification_cache_key(
        "a" * 64, "2026-12", ".pdf", "model-a", "v1"
    ) != base
