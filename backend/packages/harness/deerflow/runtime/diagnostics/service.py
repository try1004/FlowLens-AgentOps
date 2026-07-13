"""Response builders for FlowLens diagnostics endpoints."""

from __future__ import annotations

from typing import Any

from .attribution import attribute_failure
from .metrics import build_metrics
from .models import DataCompleteness, TimelinePhase
from .redaction import redact_event
from .timeline import build_timeline


def _status(record: Any) -> str:
    raw = getattr(record, "status", None)
    return str(getattr(raw, "value", raw) or "unknown")


def _timeline_warnings(timeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
    warnings: list[dict[str, Any]] = []
    for item in timeline:
        if item.get("malformed"):
            warnings.append(
                {
                    "code": "malformed_metadata",
                    "message": "Event metadata was not an object.",
                    "seq": item.get("seq"),
                }
            )
        elif item.get("phase") == "unknown":
            warnings.append(
                {
                    "code": "unknown_event_type",
                    "message": f"Unknown event type: {item.get('event_type') or '<empty>'}",
                    "seq": item.get("seq"),
                }
            )
    return warnings


def _build_timeline_page(
    events: list[dict[str, Any]],
    *,
    limit: int,
    phases: set[TimelinePhase] | None = None,
    degraded_warning: dict[str, Any] | None = None,
) -> dict[str, Any]:
    safe_events = [redact_event(event) for event in events]
    timeline = build_timeline(safe_events)
    if phases is not None:
        timeline = [item for item in timeline if item["phase"] in phases]

    has_more = len(timeline) > limit
    items = timeline[:limit]
    warnings = _timeline_warnings(items)
    if degraded_warning is not None:
        warnings.insert(0, degraded_warning)
        completeness: DataCompleteness = "degraded"
    else:
        completeness = "partial" if has_more else "complete"

    return {
        "items": items,
        "timeline": items,
        "has_more": has_more,
        "next_after_seq": int(items[-1]["seq"]) if has_more and items else None,
        "data_completeness": completeness,
        "warnings": warnings,
    }


def build_timeline_response(
    record: Any,
    events: list[dict[str, Any]],
    *,
    limit: int = 200,
    phases: set[TimelinePhase] | None = None,
    degraded_warning: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a redacted normalized timeline response for one run."""

    return {
        "run_id": getattr(record, "run_id", ""),
        "thread_id": getattr(record, "thread_id", ""),
        **_build_timeline_page(
            events,
            limit=limit,
            phases=phases,
            degraded_warning=degraded_warning,
        ),
    }


def build_diagnostics_response(
    record: Any,
    events: list[dict[str, Any]],
    *,
    limit: int = 5000,
    degraded_warning: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return redacted timeline, metrics, and failure attribution."""

    page = _build_timeline_page(events, limit=limit, degraded_warning=degraded_warning)
    timeline = page["items"]
    failure = attribute_failure(record, timeline)
    return {
        "run_id": getattr(record, "run_id", ""),
        "thread_id": getattr(record, "thread_id", ""),
        "status": _status(record),
        "metrics": build_metrics(
            record,
            timeline,
            failure_category=failure["category"],
            data_completeness=page["data_completeness"],
        ),
        "failure_attribution": failure,
        **page,
    }


def build_export_response(
    record: Any,
    events: list[dict[str, Any]],
    *,
    limit: int = 5000,
    degraded_warning: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the same stable diagnostics contract with redacted values only."""

    return build_diagnostics_response(
        record,
        events,
        limit=limit,
        degraded_warning=degraded_warning,
    )
