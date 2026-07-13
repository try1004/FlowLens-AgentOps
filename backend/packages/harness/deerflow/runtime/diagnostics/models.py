"""Data models for runtime diagnostics."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

TimelinePhase = Literal[
    "message",
    "model",
    "tool",
    "subagent",
    "middleware",
    "runtime",
    "mcp",
    "memory",
    "unknown",
]
TimelineStatus = Literal["pending", "running", "success", "error", "skipped", "unknown"]
DataCompleteness = Literal["complete", "partial", "degraded"]


@dataclass(frozen=True, slots=True)
class TimelineItem:
    """Normalized representation of a runtime event for timeline rendering."""

    seq: int
    timestamp: str
    phase: TimelinePhase
    event_type: str
    component: str
    status: TimelineStatus
    summary: str
    duration_ms: int | float | None
    span_id: str | None = None
    parent_span_id: str | None = None
    malformed: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "timestamp": self.timestamp,
            "phase": self.phase,
            "event_type": self.event_type,
            "component": self.component,
            "status": self.status,
            "summary": self.summary,
            "duration_ms": self.duration_ms,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "malformed": self.malformed,
            "metadata": self.metadata,
        }


@dataclass(frozen=True, slots=True)
class DiagnosticWarning:
    """Non-fatal issue encountered while building diagnostics."""

    code: str
    message: str
    seq: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "seq": self.seq}


@dataclass(frozen=True, slots=True)
class TimelinePage:
    """Cursor page returned by the FlowLens timeline API."""

    items: tuple[TimelineItem, ...]
    has_more: bool
    next_after_seq: int | None
    data_completeness: DataCompleteness
    warnings: tuple[DiagnosticWarning, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "items": [item.as_dict() for item in self.items],
            "has_more": self.has_more,
            "next_after_seq": self.next_after_seq,
            "data_completeness": self.data_completeness,
            "warnings": [warning.as_dict() for warning in self.warnings],
        }


@dataclass(frozen=True, slots=True)
class RunMetrics:
    """Aggregate run metrics reserved for later diagnostics tasks."""

    duration_ms: int | float | None = None
    total_events: int = 0
    total_tokens: int | None = None
    tool_calls: int = 0
    errors: int = 0


@dataclass(frozen=True, slots=True)
class FailureAttribution:
    """Structured deterministic failure attribution."""

    primary_cause: str
    contributing_causes: tuple[dict[str, Any], ...]
    phase: TimelinePhase
    confidence: float
    root_cause: str
    evidence: tuple[dict[str, Any], ...]
    suggested_action: str
