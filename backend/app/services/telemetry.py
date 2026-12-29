from __future__ import annotations

import math
import os
from collections import defaultdict
from typing import Any


LOG_EVENT_FIELDS = frozenset(
    {
        "batch_id",
        "file_id",
        "route",
        "model_used",
        "fallback_triggered",
        "attempt_count",
        "cache_hit",
        "tokens_in",
        "tokens_out",
        "status",
        "duration_ms",
    }
)


def _environment_rate(name: str) -> float | None:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return None
    rate = float(value)
    if rate < 0:
        raise ValueError(f"{name} must not be negative.")
    return rate


class Telemetry:
    def __init__(
        self,
        input_usd_per_million_tokens: float | None = None,
        output_usd_per_million_tokens: float | None = None,
    ) -> None:
        self._input_rate = (
            input_usd_per_million_tokens
            if input_usd_per_million_tokens is not None
            else _environment_rate("GEMINI_INPUT_USD_PER_1M_TOKENS")
        )
        self._output_rate = (
            output_usd_per_million_tokens
            if output_usd_per_million_tokens is not None
            else _environment_rate("GEMINI_OUTPUT_USD_PER_1M_TOKENS")
        )
        self._events: list[dict[str, Any]] = []

    def record(self, event: dict[str, Any]) -> None:
        if set(event) != LOG_EVENT_FIELDS:
            raise ValueError("Telemetry events must match the structured log allowlist.")
        if event["route"] not in {"text", "vision"}:
            raise ValueError("Telemetry route must be text or vision.")
        self._events.append(event.copy())

    def snapshot(self) -> dict[str, Any]:
        routes: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for event in self._events:
            routes[event["route"]].append(event)
        return {
            "documents": len(self._events),
            "by_route": {
                route: self._route_metrics(events)
                for route, events in sorted(routes.items())
            },
        }

    def _route_metrics(self, events: list[dict[str, Any]]) -> dict[str, Any]:
        count = len(events)
        latencies = sorted(int(event["duration_ms"]) for event in events)
        tokens_in = sum(int(event["tokens_in"] or 0) for event in events)
        tokens_out = sum(int(event["tokens_out"] or 0) for event in events)
        input_rate = self._input_rate
        output_rate = self._output_rate
        token_usage_complete = all(
            event["tokens_in"] is not None and event["tokens_out"] is not None
            for event in events
        )
        if input_rate is None or output_rate is None or not token_usage_complete:
            cost_per_document = None
            cost_per_thousand = None
        else:
            total_cost = (tokens_in * input_rate + tokens_out * output_rate) / 1_000_000
            cost_per_document = round(total_cost / count, 12) if count else 0.0
            cost_per_thousand = round(cost_per_document * 1000, 12)
        return {
            "documents": count,
            "latency_p50_ms": self._percentile(latencies, 0.50),
            "latency_p95_ms": self._percentile(latencies, 0.95),
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "tokens_in_per_document": tokens_in / count if count else 0.0,
            "tokens_out_per_document": tokens_out / count if count else 0.0,
            "token_usage_status": (
                "measured" if token_usage_complete else "[PENDING EXECUTION]"
            ),
            "estimated_cost_usd_per_document": cost_per_document,
            "estimated_cost_usd_per_1000_documents": cost_per_thousand,
            "cost_status": "measured" if cost_per_document is not None else "[PENDING EXECUTION]",
            "fallback_rate": sum(bool(event["fallback_triggered"]) for event in events) / count,
            "cache_hit_rate": sum(bool(event["cache_hit"]) for event in events) / count,
        }

    @staticmethod
    def _percentile(values: list[int], percentile: float) -> int | None:
        if not values:
            return None
        index = max(0, math.ceil(percentile * len(values)) - 1)
        return values[index]
