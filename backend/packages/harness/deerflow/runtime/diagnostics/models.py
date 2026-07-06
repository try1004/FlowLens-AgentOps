"""Data models for runtime diagnostics."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

TimelinePhase = Literal["message", "model", "tool", "subagent", "middleware", "runtime", "unknown"]
TimelineStatus = Literal["pending", "running", "success", "error", "unknown"]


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
            "metadata": self.metadata,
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
    """Failure attribution reserved for later diagnostics tasks."""

    phase: TimelinePhase
    component: str
    reason: str
    event_type: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
