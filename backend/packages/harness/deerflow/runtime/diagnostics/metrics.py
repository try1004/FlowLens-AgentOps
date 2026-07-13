"""Aggregate FlowLens metrics from run records and normalized timelines."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any

from .models import DataCompleteness, RunMetrics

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
    component = item.get("component")
    return tool_name == "task" or component == "task"


def _span_key(item: dict[str, Any], index: int) -> str:
    span_id = item.get("span_id") or _dict_or_empty(item.get("metadata")).get("span_id")
    if isinstance(span_id, str) and span_id:
        return span_id
    seq = item.get("seq")
    stable_seq = seq if isinstance(seq, int) else index
    return f"{stable_seq}:{item.get('event_type', '')}"


def _unique_count(timeline: list[dict[str, Any]], predicate) -> int:
    keys = {
        _span_key(item, index)
        for index, item in enumerate(timeline)
        if predicate(item)
    }
    return len(keys)


def build_metrics(
    record: Any,
    timeline: list[dict[str, Any]],
    *,
    failure_category: str,
    data_completeness: DataCompleteness = "complete",
) -> dict[str, Any]:
    """Return aggregate run metrics from a run record and normalized timeline."""

    timeline_items = timeline or []
    metrics = asdict(
        RunMetrics(
            duration_ms=_elapsed_ms(getattr(record, "created_at", None), getattr(record, "updated_at", None)),
            total_events=len(timeline_items),
            total_tokens=_counter(record, "total_tokens"),
            tool_calls=_unique_count(
                timeline_items,
                lambda item: item.get("phase") == "tool" and item.get("event_type") == "tool.start",
            ),
            errors=_unique_count(timeline_items, lambda item: item.get("status") == "error"),
        )
    )

    explicit_subagent_items = [item for item in timeline_items if item.get("phase") == "subagent"]
    if explicit_subagent_items:
        subagent_count = _unique_count(explicit_subagent_items, lambda item: True)
    else:
        subagent_count = _unique_count(timeline_items, _is_task_tool_start)

    metrics.update({name: _counter(record, name) for name in _COUNTER_FIELDS})
    metrics.update(
        {
            "tool_call_count": metrics["tool_calls"],
            "tool_error_count": _unique_count(
                timeline_items,
                lambda item: item.get("phase") in {"tool", "mcp"} and item.get("status") == "error",
            ),
            "subagent_count": subagent_count,
            "subagent_error_count": _unique_count(
                timeline_items,
                lambda item: item.get("phase") == "subagent" and item.get("status") == "error",
            ),
            "rollback_performed": getattr(record, "abort_action", None) == "rollback",
            "final_status": _final_status(record),
            "failure_category": failure_category,
            "data_completeness": data_completeness,
            "first_event_latency_ms": _elapsed_ms(
                getattr(record, "created_at", None),
                timeline_items[0].get("timestamp") if timeline_items else None,
            ),
        }
    )
    return metrics
