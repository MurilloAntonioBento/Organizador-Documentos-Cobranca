from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from app.schemas import CategoriaDocumento, DocumentoClassificado
from evals import run


def _classification() -> DocumentoClassificado:
    return DocumentoClassificado(
        cliente_identificado="Empresa Fictícia Aurora",
        categoria=CategoriaDocumento.NOTA_FISCAL,
        competencia="2026-12",
        nome_sugerido="2026-12_EmpresaAurora_NotaFiscal.pdf",
        confianca=96,
        justificativa="Documento fiscal sintético.",
    )


def test_EVAL_05_live_delay_sleeps_between_classifications_only(
    monkeypatch, tmp_path: Path
) -> None:
    class FakeClassifier:
        def __init__(self, *, api_key: str, model: str) -> None:
            self.calls = 0

        async def classify_text(self, *_args):
            self.calls += 1
            return _classification()

    class FakeTelemetry:
        def record(self, _event) -> None:
            pass

        def snapshot(self):
            return {"by_route": {}}

    items = [
        {"id": "d1", "route": "text", "filename": "d1.pdf", "content": "synthetic"},
        {"id": "invalid", "route": "invalid", "filename": "bad.pdf"},
        {"id": "d2", "route": "text", "filename": "d2.pdf", "content": "synthetic"},
    ]
    expected_classification = {"cliente_identificado": "Empresa Fictícia Aurora"}

    def fake_read_json(path: Path):
        if path == run.DATASET:
            return {"documents": items}
        if path == baseline:
            return json.loads(path.read_text(encoding="utf-8"))
        return {
            "documents": {
                "d1": {"classification": expected_classification},
                "d2": {"classification": expected_classification},
            }
        }

    monkeypatch.setattr(run, "_read_json", fake_read_json)
    classifier = FakeClassifier(api_key="", model="")
    monkeypatch.setattr(
        "app.services.gemini_classifier.GeminiClassifier",
        lambda **_kwargs: classifier,
    )
    monkeypatch.setattr(
        "app.services.telemetry.Telemetry",
        FakeTelemetry,
    )
    monkeypatch.setattr(run, "_write_report", lambda *args, **kwargs: None)
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        json.dumps(
            {
                "metrics": {
                    "field_accuracy": {"cliente_identificado": 0.0},
                    "review_false_negative_rate": 0.0,
                    "valid_schema_rate": 1.0,
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(run, "LIVE_BASELINE", baseline)

    sleeps: list[float] = []

    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(asyncio, "sleep", record_sleep)
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-test-key")

    assert asyncio.run(run._run_live(delay_seconds=0.5)) == 0
    assert classifier.calls == 2
    assert sleeps == [0.5]


def test_EVAL_06_delay_seconds_reads_environment_and_cli_override(
    monkeypatch,
) -> None:
    received: list[float] = []

    async def fake_run_live(delay_seconds: float) -> int:
        received.append(delay_seconds)
        return 0

    monkeypatch.setattr(run, "_run_live", fake_run_live)
    monkeypatch.delenv("EVAL_LIVE_DELAY_SECONDS", raising=False)
    monkeypatch.setattr(sys, "argv", ["evals.run", "--mode", "live"])
    assert run.main() == 0

    monkeypatch.setenv("EVAL_LIVE_DELAY_SECONDS", "1.25")
    monkeypatch.setattr(sys, "argv", ["evals.run", "--mode", "live"])
    assert run.main() == 0

    monkeypatch.setattr(
        sys,
        "argv",
        ["evals.run", "--mode", "live", "--delay-seconds", "2.5"],
    )
    assert run.main() == 0
    assert received == [0.0, 1.25, 2.5]
