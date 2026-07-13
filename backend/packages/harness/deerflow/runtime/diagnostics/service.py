"""Response builders for FlowLens diagnostics endpoints."""

from __future__ import annotations

from typing import Any

from .attribution import attribute_failure
from .metrics import build_metrics
from .timeline import build_timeline


def build_timeline_response(record: Any, events: list[dict[str, Any]]) -> dict[str, Any]:
    """Return a normalized timeline response for one run."""

    return {
        "run_id": getattr(record, "run_id", ""),
        "thread_id": getattr(record, "thread_id", ""),
        "timeline": build_timeline(events),
    }


def build_diagnostics_response(record: Any, events: list[dict[str, Any]]) -> dict[str, Any]:
    """Return timeline, metrics, and failure attribution for one run."""

    timeline = build_timeline(events)
    failure = attribute_failure(record, timeline)
    return {
        "run_id": getattr(record, "run_id", ""),
        "thread_id": getattr(record, "thread_id", ""),
        "status": str(getattr(getattr(record, "status", None), "value", getattr(record, "status", "unknown"))),
        "metrics": build_metrics(record, timeline, failure_category=failure["category"]),
        "failure_attribution": failure,
        "timeline": timeline,
    }
