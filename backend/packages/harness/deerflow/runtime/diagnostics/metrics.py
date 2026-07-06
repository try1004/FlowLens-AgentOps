"""Aggregate RunLens metrics from run records and normalized timelines."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any

from .models import RunMetrics

_COUNTER_FIELDS = (
    "total_input_tokens",
    "total_output_tokens",
    "total_tokens",
    "llm_call_count",
    "lead_agent_tokens",
    "subagent_tokens",
    "middleware_tokens",
    "message_count",
)


def _counter(record: Any, name: str) -> int:
    if record is None:
        return 0
    value = getattr(record, name, 0)
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    return 0


def _dict_or_empty(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {}


def _parse_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _elapsed_ms(start: Any, end: Any) -> int | None:
    start_dt = _parse_datetime(start)
    end_dt = _parse_datetime(end)
    if start_dt is None or end_dt is None:
        return None
    return int((end_dt - start_dt).total_seconds() * 1000)


def _final_status(record: Any) -> str:
    if record is None:
        return "unknown"
    status = getattr(record, "status", None)
    status_value = getattr(status, "value", status)
    if isinstance(status_value, str) and status_value:
        return status_value
    return "unknown"


def _is_task_tool_start(item: dict[str, Any]) -> bool:
    if item.get("phase") != "tool" or item.get("event_type") != "tool.start":
        return False
    metadata = _dict_or_empty(item.get("metadata"))
    tool_name = metadata.get("tool_name")
    component = item.get("component") if tool_name is None else None
    return tool_name == "task" or component == "task"


def build_metrics(
    record: Any,
    timeline: list[dict[str, Any]],
    *,
    failure_category: str,
) -> dict[str, Any]:
    """Return aggregate run metrics from a run record and normalized timeline."""

    timeline_items = timeline or []
    metrics = asdict(
        RunMetrics(
            duration_ms=_elapsed_ms(getattr(record, "created_at", None), getattr(record, "updated_at", None)),
            total_events=len(timeline_items),
            total_tokens=_counter(record, "total_tokens"),
            tool_calls=sum(
                1
                for item in timeline_items
                if item.get("phase") == "tool" and item.get("event_type") == "tool.start"
            ),
            errors=sum(1 for item in timeline_items if item.get("status") == "error"),
        )
    )

    metrics.update({name: _counter(record, name) for name in _COUNTER_FIELDS})
    metrics.update(
        {
            "tool_call_count": metrics["tool_calls"],
            "tool_error_count": sum(
                1 for item in timeline_items if item.get("phase") == "tool" and item.get("status") == "error"
            ),
            "subagent_count": sum(1 for item in timeline_items if item.get("phase") == "subagent")
            + sum(1 for item in timeline_items if _is_task_tool_start(item)),
            "subagent_error_count": sum(
                1 for item in timeline_items if item.get("phase") == "subagent" and item.get("status") == "error"
            ),
            "rollback_performed": getattr(record, "abort_action", None) == "rollback",
            "final_status": _final_status(record),
            "failure_category": failure_category,
            "first_event_latency_ms": _elapsed_ms(
                getattr(record, "created_at", None),
                timeline_items[0].get("timestamp") if timeline_items else None,
            ),
        }
    )
    return metrics
