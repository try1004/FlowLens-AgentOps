from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_benchmark_module():
    path = Path(__file__).parents[1] / "scripts" / "benchmark_flowlens.py"
    spec = importlib.util.spec_from_file_location("flowlens_benchmark", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load benchmark module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_benchmark_result_has_stable_fields():
    benchmark = _load_benchmark_module()

    result = benchmark.run_benchmark(event_count=100, iterations=3)

    assert set(result) == {"event_count", "iterations", "median_ms", "p95_ms"}
    assert result["event_count"] == 100
    assert result["iterations"] == 3
    assert result["median_ms"] >= 0
    assert result["p95_ms"] >= 0


def test_synthetic_events_are_deterministic_and_correlated():
    benchmark = _load_benchmark_module()

    first = benchmark.generate_events(25, seed=7)
    second = benchmark.generate_events(25, seed=7)

    assert first == second
    assert len(first) == 25
    assert [event["seq"] for event in first] == list(range(1, 26))
    assert all(event["metadata"]["span_id"] for event in first)

