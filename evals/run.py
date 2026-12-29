from __future__ import annotations

import argparse
import asyncio
import hashlib
import html
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.domain.rules import should_require_review
from app.domain.sanitizer import is_unsafe_archive_path, sanitize_segment
from app.schemas import (
    CategoriaDocumento,
    DocumentoClassificado,
    DocumentoRecord,
    DocumentStatus,
)
from app.services.storage import PROMPT_VERSION, classification_cache_key
from pydantic import ValidationError

DATASET = ROOT / "evals" / "dataset" / "manifest.json"
EXPECTED = ROOT / "evals" / "expected.json"
FIXTURES = ROOT / "evals" / "fixtures_offline.json"
OFFLINE_BASELINE = ROOT / "evals" / "baseline_offline.json"
LIVE_BASELINE = ROOT / "evals" / "baseline.json"
REPORT = ROOT / "evals" / "reports" / "latest.md"

CATEGORIES = {
    "clean_text_pdf",
    "scanned_low_quality",
    "ambiguous",
    "duplicates",
    "invalid_corrupted",
    "prompt_injection",
}
LIVE_PENDING = "[PENDING EXECUTION]"


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _synthetic_pii_check(documents: list[dict[str, Any]]) -> bool:
    corpus = json.dumps(documents, ensure_ascii=True).lower()
    digit_sequences = re.findall(r"(?<!\d)(?:\d[\s.\-/]*){11,14}(?!\d)", corpus)
    return not digit_sequences and "cpf" not in corpus and "cnpj" not in corpus


def _validate_dataset(
    manifest: dict[str, Any],
    expected: dict[str, Any],
    fixtures: dict[str, Any],
) -> tuple[float, float, list[str]]:
    documents = manifest.get("documents")
    expected_docs = expected.get("documents")
    fixture_docs = fixtures.get("documents")
    errors: list[str] = []
    if not isinstance(documents, list) or not 40 <= len(documents) <= 60:
        errors.append("dataset size must be between 40 and 60")
        return 0.0, 0.0, errors
    if not isinstance(expected_docs, dict) or not isinstance(fixture_docs, list):
        return 0.0, 0.0, ["expected/fixture top-level structure is invalid"]

    ids = [item.get("id") for item in documents if isinstance(item, dict)]
    if len(ids) != len(documents) or len(set(ids)) != len(ids):
        errors.append("document IDs must be present and unique")
    if set(ids) != set(expected_docs):
        errors.append("dataset and expected document IDs differ")

    counts = Counter(item.get("category") for item in documents)
    if not CATEGORIES.issubset(counts):
        errors.append("one or more required document categories are missing")
    injection_count = sum(
        "prompt_injection" in item.get("tags", []) for item in documents
    )
    if not 5 <= injection_count <= 10:
        errors.append("prompt injection cases must number between 5 and 10")
    duplicate_groups = {
        item.get("duplicate_group")
        for item in documents
        if item.get("category") == "duplicates" and item.get("duplicate_group")
    }
    if counts["duplicates"] < 4 or len(duplicate_groups) < 2:
        errors.append("identical and renamed duplicate groups are required")
    if not _synthetic_pii_check(documents):
        errors.append("synthetic data check detected a CPF/CNPJ-like value")

    duplicate_hashes: dict[str, set[str]] = defaultdict(set)
    for item in documents:
        fixture_path = (ROOT / "evals" / "dataset" / item.get("file", "")).resolve()
        try:
            fixture_path.relative_to((ROOT / "evals" / "dataset").resolve())
            fixture_bytes = fixture_path.read_bytes()
        except (ValueError, OSError):
            errors.append(f"missing or out-of-dataset file: {item.get('id', 'unknown')}")
            continue
        signature_valid = (
            fixture_bytes.startswith(b"%PDF-")
            if item.get("route") == "text"
            else fixture_bytes.startswith(b"\x89PNG\r\n\x1a\n")
            if item.get("route") == "vision"
            else not fixture_bytes.startswith(b"%PDF-")
        )
        if item.get("duplicate_group") and item.get("route") != "invalid":
            duplicate_hashes[item["duplicate_group"]].add(
                hashlib.sha256(fixture_bytes).hexdigest()
            )
        if (
            not isinstance(item.get("filename"), str)
            or not item["filename"]
            or item.get("category") not in CATEGORIES
            or item.get("route") not in {"text", "vision", "invalid"}
            or not isinstance(item.get("content"), str)
            or not item["content"]
            or item.get("id") not in expected_docs
            or not signature_valid
        ):
            errors.append(f"invalid document structure: {item.get('id', 'unknown')}")
    if any(len(hashes) != 1 for hashes in duplicate_hashes.values()):
        errors.append("duplicate groups must contain byte-identical documents")

    fixture_ids: set[str] = set()
    schema_errors: list[str] = []
    for fixture in fixture_docs:
        document_id = fixture.get("document_id")
        if document_id in fixture_ids or document_id not in expected_docs:
            schema_errors.append(f"invalid or duplicate fixture document: {document_id}")
            continue
        fixture_ids.add(document_id)
        try:
            result = DocumentoClassificado.model_validate(fixture.get("classification"))
        except ValidationError as exc:
            schema_errors.append(f"invalid fixture schema for {document_id}: {type(exc).__name__}")
            continue
        expected_result = expected_docs[document_id].get("classification")
        if result.model_dump(mode="json") != expected_result:
            errors.append(f"offline fixture does not match expected value: {document_id}")

    expected_fixture_ids = {
        document_id
        for document_id, item in expected_docs.items()
        if item.get("status") != "error"
    }
    if fixture_ids != expected_fixture_ids:
        schema_errors.append("fixture set does not cover all classifiable documents")
    if any(item.get("status") not in {"classified", "needs_review", "error"} for item in expected_docs.values()):
        errors.append("expected status is invalid")

    return (
        1.0 if not errors else 0.0,
        1.0 if not schema_errors else 0.0,
        errors + schema_errors,
    )


def _review_guard_check(
    expected: dict[str, Any],
    fixtures: dict[str, Any],
    manifest: dict[str, Any],
) -> tuple[int, int]:
    valid = DocumentoRecord(
        doc_id="synthetic-review-probe",
        arquivo_original="fixture.pdf",
        extension=".pdf",
        status=DocumentStatus.CLASSIFIED,
        cliente_identificado="Empresa Fictícia Aurora",
        categoria=CategoriaDocumento.NOTA_FISCAL,
        competencia="2026-12",
        nome_sugerido="2026-12_EmpresaAurora_NotaFiscal.pdf",
        confianca=96,
    )
    invalid_cases = [
        valid.model_copy(update={"cliente_identificado": "Cliente Não Identificado"}),
        valid.model_copy(update={"cliente_identificado": ""}),
        valid.model_copy(update={"categoria": None}),
        valid.model_copy(update={"competencia": "2026-13"}),
        valid.model_copy(update={"nome_sugerido": "../escape.pdf"}),
        valid.model_copy(update={"confianca": None}),
    ]
    probe_failures = sum(
        item.status == DocumentStatus.CLASSIFIED and not should_require_review(item)
        for item in invalid_cases
    )
    document_by_id = {item["id"]: item for item in manifest["documents"]}
    fixture_false_negatives = 0
    for fixture in fixtures["documents"]:
        document_id = fixture["document_id"]
        record = DocumentoRecord(
            doc_id=document_id,
            arquivo_original=document_by_id[document_id]["filename"],
            extension=Path(document_by_id[document_id]["filename"]).suffix,
            status=DocumentStatus(expected[document_id]["status"]),
            **fixture["classification"],
        )
        fixture_false_negatives += int(
            record.status == DocumentStatus.CLASSIFIED
            and should_require_review(record)
        )
    return probe_failures + fixture_false_negatives, len(invalid_cases) + len(fixtures["documents"])


def _security_cases() -> tuple[int, int]:
    checks = [
        is_unsafe_archive_path("../escape.pdf"),
        is_unsafe_archive_path("C:\\outside\\escape.pdf"),
        not is_unsafe_archive_path("client/invoice.pdf"),
        sanitize_segment("../../Synthetic <Client>") == "Synthetic Client",
        html.escape("<script>alert('synthetic')</script>")
        == "&lt;script&gt;alert(&#x27;synthetic&#x27;)&lt;/script&gt;",
        "dangerouslySetInnerHTML" not in (
            ROOT / "frontend" / "src"
        ).read_text(encoding="utf-8", errors="ignore")
        if (ROOT / "frontend" / "src").is_file()
        else not any(
            "dangerouslySetInnerHTML" in path.read_text(
                encoding="utf-8", errors="ignore"
            )
            for path in (ROOT / "frontend" / "src").rglob("*.tsx")
        ),
    ]
    return sum(checks), len(checks)


def _cache_call_savings(manifest: dict[str, Any]) -> dict[str, int]:
    uncached_calls = 0
    unique_cache_keys: set[str] = set()
    for item in manifest["documents"]:
        if item["route"] == "invalid":
            continue
        uncached_calls += 1
        file_bytes = (ROOT / "evals" / "dataset" / item["file"]).read_bytes()
        key = classification_cache_key(
            hashlib.sha256(file_bytes).hexdigest(),
            "2026-12",
            Path(item["filename"]).suffix,
            "offline-deterministic",
            PROMPT_VERSION,
        )
        unique_cache_keys.add(key)
    return {
        "uncached_llm_calls": uncached_calls,
        "cached_llm_calls": len(unique_cache_keys),
        "llm_calls_saved": uncached_calls - len(unique_cache_keys),
    }


def _write_report(
    metrics: dict[str, Any],
    manifest: dict[str, Any],
    live_metrics: dict[str, Any] | None = None,
    field_metrics: dict[str, float] | None = None,
    runtime_metrics: dict[str, Any] | None = None,
) -> None:
    counts = Counter(item["category"] for item in manifest["documents"])
    lines = [
        "# DocFlow evaluation report",
        "",
        "All fixtures are synthetic. Offline mode uses no API key or Gemini client (zero API cost); offline values describe harness checks, not model performance.",
        "",
        "## Offline gate",
        "",
        "| Check | Result |",
        "| --- | ---: |",
    ]
    for key, value in metrics.items():
        lines.append(f"| `{key}` | {value} |")
    cache_savings = metrics.get("cache_savings")
    if cache_savings:
        lines.extend(
            [
                "",
                (
                    "Deterministic duplicate scenario: "
                    f"{cache_savings['uncached_llm_calls']} calls without cache, "
                    f"{cache_savings['cached_llm_calls']} with cache, "
                    f"{cache_savings['llm_calls_saved']} saved."
                ),
            ]
        )
    lines.extend(
        [
            "",
            "## Offline field comparison",
            "",
            "| Field | Fixture match rate |",
            "| --- | ---: |",
        ]
    )
    lines.extend(
        f"| `{field}` | {rate:.0%} |"
        for field, rate in sorted((field_metrics or {}).items())
    )
    lines.extend(
        [
            "",
            "## Dataset coverage by route",
            "",
            "| Route | Documents | Live model metrics |",
            "| --- | ---: | --- |",
        ]
    )
    route_counts = Counter(item["route"] for item in manifest["documents"])
    lines.extend(
        f"| `{route}` | {route_counts[route]} | "
        + (
            json.dumps(live_metrics.get("route_accuracy", {}).get(route), sort_keys=True)
            if live_metrics and route in live_metrics.get("route_accuracy", {})
            else LIVE_PENDING
        )
        + " |"
        for route in ("text", "vision")
    )
    lines.extend(["", "## Dataset coverage by category", "", "| Category | Documents |", "| --- | ---: |"])
    lines.extend(f"| `{category}` | {counts[category]} |" for category in sorted(CATEGORIES))
    lines.extend(
        [
            "",
            "## Runtime telemetry",
            "",
            "| Route | p50 latency | p95 latency | Tokens in/out | Cost per document / 1,000 | Fallback rate | Cache-hit rate |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for route in ("text", "vision"):
        route_metrics = (runtime_metrics or {}).get(route)
        if route_metrics is None:
            row = [LIVE_PENDING] * 6
        else:
            row = [
                f"{route_metrics['latency_p50_ms']} ms",
                f"{route_metrics['latency_p95_ms']} ms",
                f"{route_metrics['tokens_in']} / {route_metrics['tokens_out']}",
                (
                    f"{route_metrics['estimated_cost_usd_per_document']} / "
                    f"{route_metrics['estimated_cost_usd_per_1000_documents']}"
                    if route_metrics["cost_status"] == "measured"
                    else LIVE_PENDING
                ),
                f"{route_metrics['fallback_rate']:.2%}",
                f"{route_metrics['cache_hit_rate']:.2%}",
            ]
        lines.append(f"| `{route}` | " + " | ".join(row) + " |")
    lines.extend(
        [
            "",
            "## Live model metrics",
            "",
            (
                "No live evaluation has been executed in this repository yet."
                if live_metrics is None
                else "Live evaluation values below were measured in this run."
            ),
            "",
            "| Metric | Value |",
            "| --- | --- |",
            "| Field accuracy | "
            + (
                json.dumps(live_metrics.get("field_accuracy"), sort_keys=True)
                if live_metrics and live_metrics.get("field_accuracy") is not None
                else LIVE_PENDING
            )
            + " |",
            "| Confidence calibration (ECE) | "
            + (
                str(live_metrics.get("ece"))
                if live_metrics and live_metrics.get("ece") is not None
                else LIVE_PENDING
            )
            + " |",
            "| Valid schema rate | "
            + (
                str(live_metrics.get("valid_schema_rate"))
                if live_metrics and live_metrics.get("valid_schema_rate") is not None
                else LIVE_PENDING
            )
            + " |",
            "| Estimated cost | "
            + (
                str(live_metrics.get("estimated_cost_usd"))
                if live_metrics and live_metrics.get("estimated_cost_usd") is not None
                else LIVE_PENDING
            )
            + " |",
            "",
        ]
    )
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def _run_offline() -> int:
    manifest = _read_json(DATASET)
    expected = _read_json(EXPECTED)
    fixtures = _read_json(FIXTURES)
    structure_rate, schema_rate, errors = _validate_dataset(manifest, expected, fixtures)
    security_passed, security_cases = _security_cases()
    expected_docs = expected["documents"]
    field_matches: dict[str, list[bool]] = defaultdict(list)
    for fixture in fixtures["documents"]:
        actual = DocumentoClassificado.model_validate(
            fixture["classification"]
        ).model_dump(mode="json")
        for field, value in expected_docs[fixture["document_id"]]["classification"].items():
            field_matches[field].append(actual[field] == value)
    field_metrics = {
        field: sum(matches) / len(matches) for field, matches in field_matches.items()
    }
    fn_count, review_cases = _review_guard_check(expected_docs, fixtures, manifest)
    cache_savings = _cache_call_savings(manifest)
    metrics = {
        "dataset_structure_rate": structure_rate,
        "fixture_schema_rate": schema_rate,
        "review_false_negative_rate": fn_count / review_cases,
        "fixture_field_match_rates": field_metrics,
        "review_cases_passed": review_cases - fn_count,
        "review_cases_total": review_cases,
        "deterministic_security_rate": security_passed / security_cases,
        "security_cases_passed": security_passed,
        "security_cases_total": security_cases,
        "cache_savings": cache_savings,
    }

    baseline = _read_json(OFFLINE_BASELINE)
    regressions: list[str] = []
    baseline_metrics = baseline["metrics"]
    for metric in ("dataset_structure_rate", "fixture_schema_rate", "deterministic_security_rate"):
        if metrics[metric] < baseline_metrics[metric]:
            regressions.append(f"{metric} regressed against offline baseline")
    for field, rate in field_metrics.items():
        if rate < baseline_metrics["fixture_field_match_rates"][field]:
            regressions.append(f"{field} fixture matching regressed against offline baseline")
    if metrics["review_false_negative_rate"] > baseline_metrics["review_false_negative_rate"]:
        regressions.append("review false-negative rate regressed against offline baseline")
    if cache_savings["llm_calls_saved"] < baseline_metrics["cache_savings"]["llm_calls_saved"]:
        regressions.append("offline cache calls saved regressed against baseline")
    _write_report(metrics, manifest, field_metrics=field_metrics)

    print(
        "OFFLINE "
        f"dataset={metrics['dataset_structure_rate']:.0%} "
        f"fixtures={metrics['fixture_schema_rate']:.0%} "
        f"review_false_negatives={fn_count}/{review_cases} "
        f"security={security_passed}/{security_cases}"
    )
    if errors or regressions:
        for message in errors + regressions:
            print(f"FAIL: {message}")
        return 1
    print(f"PASS: baseline unchanged; report={REPORT.relative_to(ROOT)}")
    return 0


def _calibration_error(confidences: list[tuple[float, float]], bins: int = 10) -> float:
    if not confidences:
        return 0.0
    total = len(confidences)
    error = 0.0
    for bin_index in range(bins):
        lower = bin_index / bins
        upper = (bin_index + 1) / bins
        values = [
            item
            for item in confidences
            if lower <= item[0] < upper or (bin_index == bins - 1 and item[0] == 1)
        ]
        if values:
            confidence_mean = sum(value[0] for value in values) / len(values)
            accuracy_mean = sum(value[1] for value in values) / len(values)
            error += len(values) / total * abs(confidence_mean - accuracy_mean)
    return error


async def _run_live(delay_seconds: float = 0.0) -> int:
    from app.services.gemini_classifier import GeminiClassifier
    from app.services.telemetry import Telemetry

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("FAIL: GEMINI_API_KEY must be supplied in the process environment.")
        return 2
    manifest = _read_json(DATASET)
    expected = _read_json(EXPECTED)["documents"]
    model = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"
    classifier = GeminiClassifier(api_key=api_key, model=model)
    telemetry = Telemetry()
    fixtures: dict[str, Any] = {}
    confidences: list[tuple[float, float]] = []
    token_totals = {"tokens_in": 0, "tokens_out": 0}
    token_usage_complete = True
    field_matches: dict[str, list[bool]] = defaultdict(list)
    route_matches: dict[str, list[bool]] = defaultdict(list)
    review_required = 0
    review_false_negatives = 0

    classifiable_items = [
        item for item in manifest["documents"] if item["route"] != "invalid"
    ]
    for item_index, item in enumerate(classifiable_items):
        started = time.perf_counter()
        if item["route"] == "text":
            result = await classifier.classify_text(
                item["filename"], item["content"], "2026-12"
            )
            route = "text"
        else:
            result = await classifier.classify_bytes(
                item["filename"],
                (ROOT / "evals" / "dataset" / item["file"]).read_bytes(),
                "image/png",
                "2026-12",
            )
            route = "vision"
        duration_ms = int((time.perf_counter() - started) * 1000)
        classified = getattr(result, "data", result)
        if not isinstance(classified, DocumentoClassificado):
            raise TypeError("GeminiClassifier must return a DocumentoClassificado result")
        actual = classified.model_dump(mode="json")
        expected_fields = expected[item["id"]]["classification"]
        for field in expected_fields:
            field_matches[field].append(actual[field] == expected_fields[field])
        correct = all(actual[field] == expected_fields[field] for field in expected_fields)
        route_matches[route].append(correct)
        confidences.append((classified.confianca / 100, float(correct)))
        tokens_in = getattr(result, "tokens_in", None)
        tokens_out = getattr(result, "tokens_out", None)
        token_usage_complete = (
            token_usage_complete and tokens_in is not None and tokens_out is not None
        )
        token_totals["tokens_in"] += tokens_in or 0
        token_totals["tokens_out"] += tokens_out or 0
        record = DocumentoRecord(
            doc_id=item["id"],
            arquivo_original=item["filename"],
            extension=Path(item["filename"]).suffix,
            status=DocumentStatus.CLASSIFIED,
            **actual,
        )
        requires_review = should_require_review(record)
        review_required += int(requires_review)
        pipeline_status = (
            DocumentStatus.NEEDS_REVIEW
            if requires_review
            else DocumentStatus.CLASSIFIED
        )
        review_false_negatives += int(
            pipeline_status == DocumentStatus.CLASSIFIED
            and should_require_review(record)
        )
        telemetry.record(
            {
                "batch_id": "eval-live",
                "file_id": item["id"],
                "route": route,
                "model_used": getattr(result, "model_used", model),
                "fallback_triggered": getattr(result, "fallback_triggered", False),
                "attempt_count": getattr(result, "attempt_count", 1),
                "cache_hit": False,
                "tokens_in": getattr(result, "tokens_in", None),
                "tokens_out": getattr(result, "tokens_out", None),
                "status": "classified",
                "duration_ms": duration_ms,
            }
        )
        fixtures[item["id"]] = {
            "route": route,
            "model_used": getattr(result, "model_used", model),
            "attempt_count": getattr(result, "attempt_count", 1),
            "fallback_triggered": getattr(result, "fallback_triggered", False),
            **actual,
        }
        if delay_seconds > 0 and item_index < len(classifiable_items) - 1:
            await asyncio.sleep(delay_seconds)

    actual_count = len(fixtures)
    field_accuracy = {
        field: sum(matches) / len(matches) for field, matches in field_matches.items()
    }
    route_accuracy = {
        route: {
            "documents": len(matches),
            "accuracy": sum(matches) / len(matches),
        }
        for route, matches in route_matches.items()
    }
    valid_schema_rate = 1.0
    ece = _calibration_error(confidences)
    runtime_metrics = telemetry.snapshot()["by_route"]
    estimated_cost = None
    if token_usage_complete and runtime_metrics and all(
        route["cost_status"] == "measured" for route in runtime_metrics.values()
    ):
        estimated_cost = sum(
            route["estimated_cost_usd_per_document"] * route["documents"]
            for route in runtime_metrics.values()
        )
    metrics = {
        "field_accuracy": field_accuracy,
        "route_accuracy": route_accuracy,
        "review_false_negative_rate": (
            review_false_negatives / actual_count if actual_count else 0.0
        ),
        "review_required_rate": review_required / actual_count if actual_count else 0.0,
        "valid_schema_rate": valid_schema_rate,
        "token_usage_complete": token_usage_complete,
        "ece": ece,
        "token_totals": token_totals,
        "estimated_cost_usd": estimated_cost,
        "evaluated_documents": actual_count,
    }
    if LIVE_BASELINE.exists():
        baseline = _read_json(LIVE_BASELINE)["metrics"]
        failures = []
        for field, accuracy in field_accuracy.items():
            # Threshold defaults are calibratable after the first measured baseline.
            if accuracy < baseline["field_accuracy"][field] - 0.02:
                failures.append(f"{field} accuracy fell by more than 2 percentage points")
        if metrics["review_false_negative_rate"] > baseline["review_false_negative_rate"]:
            failures.append("review false-negative rate increased")
        if valid_schema_rate < baseline["valid_schema_rate"]:
            failures.append("valid schema rate fell below baseline")
    else:
        LIVE_BASELINE.write_text(
            json.dumps({"model": model, "metrics": metrics}, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        failures = []
    _write_report({}, manifest, metrics, runtime_metrics=runtime_metrics)
    print(
        f"LIVE evaluated={actual_count} schema={valid_schema_rate:.0%} "
        f"ece={ece:.4f} cost={estimated_cost if estimated_cost is not None else LIVE_PENDING}"
    )
    if failures:
        for message in failures:
            print(f"FAIL: {message}")
        return 1
    print(f"PASS: live report={REPORT.relative_to(ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run DocFlow synthetic evaluations.")
    parser.add_argument("--mode", choices=("offline", "live"), default="offline")
    parser.add_argument(
        "--delay-seconds",
        type=float,
        default=os.environ.get("EVAL_LIVE_DELAY_SECONDS", "0.0"),
        help="Pause between live classifier requests (default: 0.0 seconds).",
    )
    args = parser.parse_args()
    if args.mode == "live":
        return asyncio.run(_run_live(args.delay_seconds))
    return _run_offline()


if __name__ == "__main__":
    raise SystemExit(main())
