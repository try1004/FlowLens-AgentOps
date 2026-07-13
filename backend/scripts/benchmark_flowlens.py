"""Measure FlowLens diagnostics aggregation with deterministic synthetic events."""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from deerflow.runtime.diagnostics.service import build_diagnostics_response

DEFAULT_SEED = 20260713

_EVENT_TEMPLATES = (
    ("llm.human.input", "message", "human", "success"),
    ("llm.ai.response", "message", "lead_agent", "success"),
    ("tool.start", "trace", "bash", "running"),
    ("tool.end", "trace", "bash", "success"),
    ("subagent.start", "trace", "research", "running"),
    ("subagent.end", "trace", "research", "success"),
    ("mcp.tool.start", "trace", "github", "running"),
    ("mcp.tool.end", "trace", "github", "success"),
    ("memory.inject.start", "trace", "memory", "running"),
    ("memory.inject.end", "trace", "memory", "success"),
    ("middleware:guardrail", "middleware", "guardrail", "success"),
    ("run.progress", "lifecycle", "runtime", "running"),
)


def generate_events(event_count: int, *, seed: int = DEFAULT_SEED) -> list[dict[str, Any]]:
    """Return deterministic privacy-safe events with realistic phase distribution."""

    if event_count < 1:
        raise ValueError("event_count must be positive")

    randomizer = random.Random(seed)
    started_at = datetime(2026, 7, 13, tzinfo=UTC)
    events: list[dict[str, Any]] = []
    active_parent = "run-0"

    for seq in range(1, event_count + 1):
        event_type, category, component, status = randomizer.choice(_EVENT_TEMPLATES)
        span_id = f"span-{seq}"
        metadata: dict[str, Any] = {
            "component": component,
            "status": status,
            "span_id": span_id,
            "parent_span_id": active_parent,
            "duration_ms": randomizer.randint(1, 250),
        }
        if event_type.startswith("tool."):
            metadata["tool_name"] = component
        elif event_type.startswith("subagent."):
            metadata["subagent"] = component
        elif event_type.startswith("mcp."):
            metadata.update({"server_name": component, "tool_name": "search_code"})
        elif event_type.startswith("llm.ai"):
            metadata.update(
                {
                    "caller": component,
                    "usage": {"input_tokens": 32, "output_tokens": 16, "total_tokens": 48},
                }
            )

        events.append(
            {
                "thread_id": "benchmark-thread",
                "run_id": "benchmark-run",
                "seq": seq,
                "event_type": event_type,
                "category": category,
                "content": {"type": component, "content": f"Synthetic event {seq}"},
                "metadata": metadata,
                "created_at": (started_at + timedelta(milliseconds=seq)).isoformat(),
            }
        )
        if event_type.endswith(".start"):
            active_parent = span_id
        elif event_type.endswith(".end"):
            active_parent = "run-0"

    return events


def _record(event_count: int) -> SimpleNamespace:
    return SimpleNamespace(
        run_id="benchmark-run",
        thread_id="benchmark-thread",
        status=SimpleNamespace(value="success"),
        error=None,
        abort_action=None,
        created_at="2026-07-13T00:00:00+00:00",
        updated_at="2026-07-13T00:01:00+00:00",
        total_tokens=event_count * 48,
        llm_call_count=event_count // 12,
    )


def _percentile(samples: list[float], percentile: float) -> float:
    ordered = sorted(samples)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def run_benchmark(*, event_count: int, iterations: int) -> dict[str, int | float]:
    """Benchmark the in-process redaction, Timeline, Metrics, and Attribution path."""

    if iterations < 1:
        raise ValueError("iterations must be positive")

    events = generate_events(event_count)
    record = _record(event_count)
    build_diagnostics_response(record, events, limit=event_count)

    samples_ms: list[float] = []
    for _ in range(iterations):
        started_ns = time.perf_counter_ns()
        build_diagnostics_response(record, events, limit=event_count)
        samples_ms.append((time.perf_counter_ns() - started_ns) / 1_000_000)

    return {
        "event_count": event_count,
        "iterations": iterations,
        "median_ms": round(statistics.median(samples_ms), 4),
        "p95_ms": round(_percentile(samples_ms, 0.95), 4),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=int, default=2000)
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    result = run_benchmark(event_count=args.events, iterations=args.iterations)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(f"{rendered}\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

