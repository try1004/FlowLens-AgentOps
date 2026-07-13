"""Normalize runtime events into FlowLens timeline items."""

from __future__ import annotations

from typing import Any

from .models import TimelineItem, TimelinePhase, TimelineStatus

_RUNTIME_CATEGORIES = {"error", "outputs", "lifecycle"}


def _dict_or_empty(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {}


def _event_text(content: Any) -> str | None:
    if isinstance(content, str) and content:
        return content
    if not isinstance(content, dict):
        return None

    for key in ("content", "text", "action", "name"):
        value = content.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _phase_for(event_type: str, category: str) -> TimelinePhase:
    if event_type in {"llm.human.input", "llm.tool.result"}:
        return "message"
    if event_type.startswith("llm.ai") or event_type == "llm.error":
        return "model"
    if event_type.startswith("tool."):
        return "tool"
    if event_type.startswith("subagent."):
        return "subagent"
    if category == "middleware" or event_type.startswith("middleware:"):
        return "middleware"
    if event_type.startswith("run.") or category in _RUNTIME_CATEGORIES:
        return "runtime"
    if category == "message":
        return "message"
    return "unknown"


def _status_for(event_type: str, phase: TimelinePhase, category: str) -> TimelineStatus:
    if phase == "unknown":
        return "unknown"
    if event_type.endswith(".error") or event_type == "llm.error" or category == "error":
        return "error"
    if event_type.endswith(".start"):
        return "running"
    if event_type.endswith(".end") or event_type.endswith(".result") or event_type.endswith(".response"):
        return "success"
    return "unknown"


def _component_for(event_type: str, phase: TimelinePhase, content: Any, metadata: dict[str, Any]) -> str:
    if phase == "model":
        return str(metadata.get("caller") or metadata.get("agent") or metadata.get("model") or "lead_agent")
    if phase == "tool":
        content_dict = _dict_or_empty(content)
        return str(metadata.get("tool_name") or content_dict.get("name") or metadata.get("name") or "tool")
    if phase == "subagent":
        return str(metadata.get("subagent") or metadata.get("agent") or "subagent")
    if phase == "middleware":
        return str(metadata.get("middleware") or event_type.removeprefix("middleware:") or "middleware")
    if phase == "runtime":
        return "runtime"
    if phase == "message":
        content_dict = _dict_or_empty(content)
        return str(content_dict.get("type") or metadata.get("role") or "message")
    return "unknown"


def _duration_ms(metadata: dict[str, Any]) -> int | float | None:
    value = metadata.get("duration_ms", metadata.get("latency_ms"))
    if isinstance(value, int | float) and not isinstance(value, bool):
        return value
    return None


def _summary_for(event_type: str, content: Any, metadata: dict[str, Any]) -> str:
    return (
        _event_text(content)
        or _string_metadata(metadata, "reason")
        or _string_metadata(metadata, "error_type")
        or event_type
    )


def _string_metadata(metadata: dict[str, Any], key: str) -> str | None:
    value = metadata.get(key)
    if isinstance(value, str) and value:
        return value
    return None


def normalize_event(event: dict[str, Any]) -> dict[str, Any]:
    """Normalize one run event into a timeline item dict."""

    metadata = _dict_or_empty(event.get("metadata"))
    content = event.get("content")
    event_type = str(event.get("event_type") or "")
    category = str(event.get("category") or "")
    phase = _phase_for(event_type, category)

    return TimelineItem(
        seq=int(event.get("seq") or 0),
        timestamp=str(event.get("created_at") or ""),
        phase=phase,
        event_type=event_type,
        component=_component_for(event_type, phase, content, metadata),
        status=_status_for(event_type, phase, category),
        summary=_summary_for(event_type, content, metadata),
        duration_ms=_duration_ms(metadata),
        metadata=metadata,
    ).as_dict()


def build_timeline(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return normalized timeline items sorted by sequence and timestamp."""

    return [normalize_event(event) for event in sorted(events, key=lambda item: (item.get("seq") or 0, item.get("created_at") or ""))]
