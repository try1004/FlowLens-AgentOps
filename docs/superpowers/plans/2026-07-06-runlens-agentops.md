# RunLens AgentOps Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a backend-only RunLens AgentOps diagnostic layer that exposes per-run execution timelines, health metrics, and failure attribution for LangGraph Agent runs.

**Architecture:** Add a focused `deerflow.runtime.diagnostics` package that transforms existing `RunEventStore` records and `RunRecord` snapshots into stable timeline, metrics, and failure dictionaries. Wire two read-only FastAPI endpoints into the existing thread run router, then add lightweight RunJournal tool-event instrumentation so future timelines include explicit tool start/end/error phases.

**Tech Stack:** Python 3.12, FastAPI, Pydantic-style router responses, LangGraph/LangChain callbacks, RunJournal, RunEventStore, RunManager, Pytest

---

## File Structure

- Create: `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`
  - Public exports for timeline, metrics, attribution, and combined diagnostics builders.
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/models.py`
  - String constants and small dataclasses for normalized timeline items, metrics, failure details, and diagnostics.
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/timeline.py`
  - Converts raw `RunEventStore` dict rows into stable timeline item dicts.
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/metrics.py`
  - Aggregates run-level health metrics from `RunRecord` plus normalized timeline items.
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/attribution.py`
  - Classifies final failure category from run status, run error, and timeline evidence.
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/service.py`
  - Orchestrates timeline, metrics, and attribution into API-ready response dicts.
- Modify: `backend/packages/harness/deerflow/runtime/journal.py`
  - Add tool start/end/error trace events and latency tracking with minimal metadata.
- Modify: `backend/app/gateway/routers/thread_runs.py`
  - Add `GET /api/threads/{thread_id}/runs/{run_id}/timeline` and `GET /api/threads/{thread_id}/runs/{run_id}/diagnostics`.
- Create: `backend/tests/test_runlens_timeline.py`
  - Unit tests for raw event normalization and ordering.
- Create: `backend/tests/test_runlens_metrics.py`
  - Unit tests for metrics aggregation.
- Create: `backend/tests/test_runlens_attribution.py`
  - Unit tests for failure classification priority and evidence.
- Create: `backend/tests/test_thread_run_diagnostics_api.py`
  - Router tests for the two diagnostic endpoints.
- Create: `backend/tests/test_run_journal_tool_events.py`
  - Unit tests for RunJournal tool start/end/error event emission.
- Modify: `backend/CLAUDE.md`
  - Add a concise RunLens AgentOps backend development note.
- Modify: `backend/docs/README.md`
  - Link to the new RunLens docs note if a docs file is added in this plan.
- Create: `backend/docs/RUNLENS_AGENTOPS.md`
  - Developer-facing overview and curl examples for the diagnostic endpoints.

---

### Task 1: Diagnostics Models And Timeline Normalization

**Files:**
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/models.py`
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/timeline.py`
- Create: `backend/tests/test_runlens_timeline.py`

- [ ] **Step 1: Write failing timeline tests**

Create `backend/tests/test_runlens_timeline.py`:

```python
from deerflow.runtime.diagnostics.timeline import build_timeline


def _event(seq, event_type, category, content="", metadata=None, created_at=None):
    return {
        "thread_id": "thread-1",
        "run_id": "run-1",
        "seq": seq,
        "event_type": event_type,
        "category": category,
        "content": content,
        "metadata": metadata or {},
        "created_at": created_at or f"2026-07-06T00:00:{seq:02d}+00:00",
    }


def test_timeline_orders_by_seq_not_input_order():
    events = [
        _event(3, "run.end", "outputs"),
        _event(1, "llm.human.input", "message"),
        _event(2, "llm.ai.response", "message"),
    ]

    timeline = build_timeline(events)

    assert [item["seq"] for item in timeline] == [1, 2, 3]


def test_timeline_maps_known_runtime_events_to_phases():
    events = [
        _event(1, "llm.human.input", "message", {"type": "human", "content": "hi"}),
        _event(2, "llm.ai.response", "message", {"type": "ai", "content": "hello"}, {"latency_ms": 120, "usage": {"total_tokens": 9}}),
        _event(3, "tool.start", "trace", {"name": "bash"}, {"tool_call_id": "tool-1"}),
        _event(4, "tool.error", "trace", "exit code 1", {"tool_name": "bash", "duration_ms": 42}),
        _event(5, "middleware:guardrail", "middleware", {"action": "deny"}, {"reason": "blocked"}),
        _event(6, "run.error", "error", "boom", {"error_type": "RuntimeError"}),
    ]

    timeline = build_timeline(events)

    assert [item["phase"] for item in timeline] == ["message", "model", "tool", "tool", "middleware", "runtime"]
    assert timeline[1]["component"] == "lead_agent"
    assert timeline[1]["duration_ms"] == 120
    assert timeline[3]["status"] == "error"
    assert timeline[3]["component"] == "bash"
    assert "exit code 1" in timeline[3]["summary"]


def test_timeline_keeps_unknown_events_without_crashing():
    events = [_event(1, "custom.future.event", "future", {"x": 1})]

    timeline = build_timeline(events)

    assert len(timeline) == 1
    assert timeline[0]["phase"] == "unknown"
    assert timeline[0]["event_type"] == "custom.future.event"
    assert timeline[0]["status"] == "unknown"


def test_timeline_handles_malformed_content_and_metadata():
    events = [
        {
            "thread_id": "thread-1",
            "run_id": "run-1",
            "seq": 1,
            "event_type": "llm.ai.response",
            "category": "message",
            "content": ["not", "a", "dict"],
            "metadata": "not-a-dict",
            "created_at": "2026-07-06T00:00:01+00:00",
        }
    ]

    timeline = build_timeline(events)

    assert timeline[0]["phase"] == "model"
    assert timeline[0]["metadata"] == {}
    assert timeline[0]["summary"] == "llm.ai.response"
```

- [ ] **Step 2: Run timeline tests and verify they fail**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_runlens_timeline.py -q
```

Expected: fail with `ModuleNotFoundError: No module named 'deerflow.runtime.diagnostics'`.

- [ ] **Step 3: Add diagnostics models**

Create `backend/packages/harness/deerflow/runtime/diagnostics/models.py`:

```python
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

TimelinePhase = Literal["message", "model", "tool", "subagent", "middleware", "runtime", "unknown"]
TimelineStatus = Literal["pending", "running", "success", "error", "interrupted", "unknown"]


@dataclass(frozen=True)
class TimelineItem:
    seq: int
    timestamp: str
    phase: TimelinePhase
    event_type: str
    component: str
    status: TimelineStatus
    summary: str
    duration_ms: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RunMetrics:
    duration_ms: int | None = None
    first_event_latency_ms: int | None = None
    llm_call_count: int = 0
    tool_call_count: int = 0
    tool_error_count: int = 0
    subagent_count: int = 0
    subagent_error_count: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_tokens: int = 0
    lead_agent_tokens: int = 0
    subagent_tokens: int = 0
    middleware_tokens: int = 0
    message_count: int = 0
    rollback_performed: bool = False
    final_status: str = "unknown"
    failure_category: str = "NONE"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FailureAttribution:
    category: str
    phase: str
    confidence: float
    root_cause: str
    evidence: list[dict[str, Any]] = field(default_factory=list)
    suggested_action: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
```

- [ ] **Step 4: Add timeline normalization**

Create `backend/packages/harness/deerflow/runtime/diagnostics/timeline.py`:

```python
from __future__ import annotations

from typing import Any

from .models import TimelineItem


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _content_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        content = value.get("content")
        if isinstance(content, str):
            return content
        text = value.get("text")
        if isinstance(text, str):
            return text
    return ""


def _phase(event_type: str, category: str) -> str:
    if event_type in {"llm.human.input", "llm.tool.result"}:
        return "message"
    if event_type.startswith("llm.ai") or event_type in {"llm.error"}:
        return "model"
    if event_type.startswith("tool."):
        return "tool"
    if event_type.startswith("subagent."):
        return "subagent"
    if category == "middleware" or event_type.startswith("middleware:"):
        return "middleware"
    if event_type.startswith("run.") or category in {"error", "outputs", "lifecycle"}:
        return "runtime"
    if category == "message":
        return "message"
    return "unknown"


def _status(event_type: str, metadata: dict[str, Any]) -> str:
    raw = metadata.get("status")
    if raw in {"pending", "running", "success", "error", "interrupted"}:
        return raw
    if "error" in event_type:
        return "error"
    if event_type.endswith(".start") or event_type == "run.start":
        return "running"
    if event_type.endswith(".end") or event_type.endswith(".response") or event_type.endswith(".result"):
        return "success"
    return "unknown"


def _component(event_type: str, phase: str, content: Any, metadata: dict[str, Any]) -> str:
    if phase == "tool":
        return str(metadata.get("tool_name") or _as_dict(content).get("name") or "tool")
    if phase == "subagent":
        return str(metadata.get("subagent_type") or metadata.get("subagent_name") or "subagent")
    if phase == "model":
        caller = metadata.get("caller")
        return str(caller or "lead_agent")
    if phase == "middleware":
        name = _as_dict(content).get("name") or metadata.get("middleware")
        return str(name or event_type.removeprefix("middleware:") or "middleware")
    if phase == "runtime":
        return "runtime"
    return "agent"


def _summary(event_type: str, content: Any, metadata: dict[str, Any]) -> str:
    text = _content_text(content).strip()
    if text:
        return text[:300]
    if isinstance(content, dict):
        action = content.get("action")
        name = content.get("name")
        if action and name:
            return f"{name}: {action}"
        if action:
            return str(action)
    reason = metadata.get("reason") or metadata.get("error_type")
    if reason:
        return f"{event_type}: {reason}"
    return event_type


def normalize_event(event: dict[str, Any]) -> dict[str, Any]:
    metadata = _as_dict(event.get("metadata"))
    content = event.get("content")
    event_type = str(event.get("event_type") or "unknown")
    category = str(event.get("category") or "unknown")
    phase = _phase(event_type, category)
    item = TimelineItem(
        seq=int(event.get("seq") or 0),
        timestamp=str(event.get("created_at") or ""),
        phase=phase,  # type: ignore[arg-type]
        event_type=event_type,
        component=_component(event_type, phase, content, metadata),
        status=_status(event_type, metadata),  # type: ignore[arg-type]
        duration_ms=metadata.get("duration_ms") if isinstance(metadata.get("duration_ms"), int) else metadata.get("latency_ms"),
        summary=_summary(event_type, content, metadata),
        metadata=metadata,
    )
    return item.to_dict()


def build_timeline(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [normalize_event(event) for event in sorted(events, key=lambda e: (int(e.get("seq") or 0), str(e.get("created_at") or "")))]
```

- [ ] **Step 5: Add public exports**

Create `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`:

```python
from .timeline import build_timeline, normalize_event

__all__ = [
    "build_timeline",
    "normalize_event",
]
```

- [ ] **Step 6: Run timeline tests and verify they pass**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_runlens_timeline.py -q
```

Expected: 4 passed.

- [ ] **Step 7: Commit timeline foundation**

```powershell
git add backend/packages/harness/deerflow/runtime/diagnostics backend/tests/test_runlens_timeline.py
git commit -m "feat(runlens): add run timeline normalization"
```

---

### Task 2: Run Metrics Aggregation

**Files:**
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/metrics.py`
- Modify: `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`
- Create: `backend/tests/test_runlens_metrics.py`

- [ ] **Step 1: Write failing metrics tests**

Create `backend/tests/test_runlens_metrics.py`:

```python
from types import SimpleNamespace

from deerflow.runtime.diagnostics.metrics import build_metrics


def _record(**overrides):
    values = {
        "status": SimpleNamespace(value="success"),
        "created_at": "2026-07-06T00:00:00+00:00",
        "updated_at": "2026-07-06T00:00:03+00:00",
        "total_input_tokens": 10,
        "total_output_tokens": 15,
        "total_tokens": 25,
        "llm_call_count": 2,
        "lead_agent_tokens": 20,
        "subagent_tokens": 5,
        "middleware_tokens": 0,
        "message_count": 4,
        "abort_action": "interrupt",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_metrics_prefers_run_record_token_counters():
    timeline = [
        {"phase": "model", "event_type": "llm.ai.response", "status": "success", "metadata": {"usage": {"total_tokens": 999}}, "timestamp": "2026-07-06T00:00:01+00:00"},
    ]

    metrics = build_metrics(_record(), timeline, failure_category="NONE")

    assert metrics["total_input_tokens"] == 10
    assert metrics["total_output_tokens"] == 15
    assert metrics["total_tokens"] == 25
    assert metrics["llm_call_count"] == 2
    assert metrics["final_status"] == "success"


def test_metrics_counts_tools_subagents_errors_and_rollback():
    timeline = [
        {"phase": "tool", "event_type": "tool.start", "status": "running", "timestamp": "2026-07-06T00:00:01+00:00", "metadata": {"tool_name": "bash"}},
        {"phase": "tool", "event_type": "tool.error", "status": "error", "timestamp": "2026-07-06T00:00:02+00:00", "metadata": {"tool_name": "bash"}},
        {"phase": "tool", "event_type": "tool.start", "status": "running", "timestamp": "2026-07-06T00:00:03+00:00", "metadata": {"tool_name": "task"}},
        {"phase": "subagent", "event_type": "subagent.error", "status": "error", "timestamp": "2026-07-06T00:00:04+00:00", "metadata": {}},
    ]

    metrics = build_metrics(_record(status=SimpleNamespace(value="error"), abort_action="rollback"), timeline, failure_category="CHECKPOINT_ROLLBACK")

    assert metrics["tool_call_count"] == 2
    assert metrics["tool_error_count"] == 1
    assert metrics["subagent_count"] == 2
    assert metrics["subagent_error_count"] == 1
    assert metrics["rollback_performed"] is True
    assert metrics["failure_category"] == "CHECKPOINT_ROLLBACK"


def test_metrics_handles_missing_record():
    metrics = build_metrics(None, [], failure_category="UNKNOWN_RUNTIME_ERROR")

    assert metrics["final_status"] == "unknown"
    assert metrics["total_tokens"] == 0
    assert metrics["failure_category"] == "UNKNOWN_RUNTIME_ERROR"
```

- [ ] **Step 2: Run metrics tests and verify they fail**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_runlens_metrics.py -q
```

Expected: fail with `ModuleNotFoundError` for `deerflow.runtime.diagnostics.metrics`.

- [ ] **Step 3: Implement metrics aggregation**

Create `backend/packages/harness/deerflow/runtime/diagnostics/metrics.py`:

```python
from __future__ import annotations

from datetime import datetime
from typing import Any

from .models import RunMetrics


def _status_value(record: Any | None) -> str:
    if record is None:
        return "unknown"
    status = getattr(record, "status", None)
    value = getattr(status, "value", None)
    return str(value or status or "unknown")


def _int_attr(record: Any | None, name: str) -> int:
    if record is None:
        return 0
    value = getattr(record, name, 0)
    return int(value or 0)


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _duration_ms(start: str | None, end: str | None) -> int | None:
    start_dt = _parse_ts(start)
    end_dt = _parse_ts(end)
    if start_dt is None or end_dt is None:
        return None
    return max(0, int((end_dt - start_dt).total_seconds() * 1000))


def _tool_name(item: dict[str, Any]) -> str:
    metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    return str(metadata.get("tool_name") or item.get("component") or "")


def build_metrics(record: Any | None, timeline: list[dict[str, Any]], *, failure_category: str) -> dict[str, Any]:
    tool_starts = [item for item in timeline if item.get("phase") == "tool" and item.get("event_type") == "tool.start"]
    tool_errors = [item for item in timeline if item.get("phase") == "tool" and item.get("status") == "error"]
    subagent_events = [item for item in timeline if item.get("phase") == "subagent"]
    task_tool_starts = [item for item in tool_starts if _tool_name(item) == "task"]
    subagent_errors = [item for item in subagent_events if item.get("status") == "error"]

    first_event_ts = timeline[0].get("timestamp") if timeline else None
    first_event_latency = _duration_ms(getattr(record, "created_at", None) if record is not None else None, first_event_ts)

    metrics = RunMetrics(
        duration_ms=_duration_ms(getattr(record, "created_at", None) if record is not None else None, getattr(record, "updated_at", None) if record is not None else None),
        first_event_latency_ms=first_event_latency,
        llm_call_count=_int_attr(record, "llm_call_count"),
        tool_call_count=len(tool_starts),
        tool_error_count=len(tool_errors),
        subagent_count=len(subagent_events) + len(task_tool_starts),
        subagent_error_count=len(subagent_errors),
        total_input_tokens=_int_attr(record, "total_input_tokens"),
        total_output_tokens=_int_attr(record, "total_output_tokens"),
        total_tokens=_int_attr(record, "total_tokens"),
        lead_agent_tokens=_int_attr(record, "lead_agent_tokens"),
        subagent_tokens=_int_attr(record, "subagent_tokens"),
        middleware_tokens=_int_attr(record, "middleware_tokens"),
        message_count=_int_attr(record, "message_count"),
        rollback_performed=getattr(record, "abort_action", None) == "rollback",
        final_status=_status_value(record),
        failure_category=failure_category,
    )
    return metrics.to_dict()
```

- [ ] **Step 4: Export metrics**

Modify `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`:

```python
from .metrics import build_metrics
from .timeline import build_timeline, normalize_event

__all__ = [
    "build_metrics",
    "build_timeline",
    "normalize_event",
]
```

- [ ] **Step 5: Run metrics tests and verify they pass**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_runlens_metrics.py tests/test_runlens_timeline.py -q
```

Expected: all tests pass.

- [ ] **Step 6: Commit metrics aggregation**

```powershell
git add backend/packages/harness/deerflow/runtime/diagnostics backend/tests/test_runlens_metrics.py
git commit -m "feat(runlens): aggregate run health metrics"
```

---

### Task 3: Failure Attribution Engine

**Files:**
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/attribution.py`
- Modify: `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`
- Create: `backend/tests/test_runlens_attribution.py`

- [ ] **Step 1: Write failing attribution tests**

Create `backend/tests/test_runlens_attribution.py`:

```python
from types import SimpleNamespace

from deerflow.runtime.diagnostics.attribution import attribute_failure


def _record(status="error", error="boom", abort_action="interrupt"):
    return SimpleNamespace(status=SimpleNamespace(value=status), error=error, abort_action=abort_action)


def _item(seq, phase, event_type, status="error", summary="evidence", metadata=None):
    return {
        "seq": seq,
        "phase": phase,
        "event_type": event_type,
        "status": status,
        "summary": summary,
        "metadata": metadata or {},
    }


def test_successful_run_has_no_failure():
    result = attribute_failure(_record(status="success", error=None), [])

    assert result["category"] == "NONE"
    assert result["confidence"] == 1.0
    assert result["evidence"] == []


def test_rollback_takes_priority_over_tool_error():
    timeline = [_item(2, "tool", "tool.error", summary="bash failed")]

    result = attribute_failure(_record(status="error", error="Rolled back by user", abort_action="rollback"), timeline)

    assert result["category"] == "CHECKPOINT_ROLLBACK"
    assert result["phase"] == "runtime"


def test_guardrail_denial_takes_priority_over_tool_error():
    timeline = [
        _item(1, "middleware", "middleware:guardrail", summary="denied", metadata={"reason": "blocked"}),
        _item(2, "tool", "tool.error", summary="tool blocked"),
    ]

    result = attribute_failure(_record(), timeline)

    assert result["category"] == "GUARDRAIL_DENIED"
    assert result["evidence"][0]["seq"] == 1


def test_subagent_timeout_detected_from_summary():
    timeline = [_item(3, "subagent", "subagent.error", summary="Task timed out after 5 minutes")]

    result = attribute_failure(_record(), timeline)

    assert result["category"] == "SUBAGENT_TIMEOUT"
    assert "timed out" in result["root_cause"].lower()


def test_tool_error_detected():
    timeline = [_item(4, "tool", "tool.error", summary="exit code 1")]

    result = attribute_failure(_record(), timeline)

    assert result["category"] == "TOOL_ERROR"
    assert result["phase"] == "tool"


def test_model_error_detected():
    timeline = [_item(5, "model", "llm.error", summary="provider unavailable")]

    result = attribute_failure(_record(), timeline)

    assert result["category"] == "MODEL_ERROR"


def test_unknown_runtime_error_when_no_specific_evidence():
    result = attribute_failure(_record(status="error", error="boom"), [])

    assert result["category"] == "UNKNOWN_RUNTIME_ERROR"
    assert result["evidence"][0]["summary"] == "boom"
```

- [ ] **Step 2: Run attribution tests and verify they fail**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_runlens_attribution.py -q
```

Expected: fail with `ModuleNotFoundError` for `deerflow.runtime.diagnostics.attribution`.

- [ ] **Step 3: Implement failure attribution**

Create `backend/packages/harness/deerflow/runtime/diagnostics/attribution.py`:

```python
from __future__ import annotations

from typing import Any

from .models import FailureAttribution


def _status(record: Any | None) -> str:
    if record is None:
        return "unknown"
    raw = getattr(record, "status", None)
    return str(getattr(raw, "value", raw) or "unknown")


def _evidence(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "seq": item.get("seq"),
        "event_type": item.get("event_type"),
        "summary": item.get("summary"),
    }


def _result(category: str, phase: str, confidence: float, root_cause: str, evidence: list[dict[str, Any]], suggested_action: str) -> dict[str, Any]:
    return FailureAttribution(
        category=category,
        phase=phase,
        confidence=confidence,
        root_cause=root_cause,
        evidence=evidence,
        suggested_action=suggested_action,
    ).to_dict()


def _find(timeline: list[dict[str, Any]], predicate) -> dict[str, Any] | None:
    for item in timeline:
        if predicate(item):
            return item
    return None


def attribute_failure(record: Any | None, timeline: list[dict[str, Any]]) -> dict[str, Any]:
    status = _status(record)
    if status == "success":
        return _result("NONE", "runtime", 1.0, "Run completed successfully.", [], "No action required.")

    abort_action = getattr(record, "abort_action", None) if record is not None else None
    error = str(getattr(record, "error", "") or "")

    if abort_action == "rollback" or "rolled back" in error.lower():
        return _result(
            "CHECKPOINT_ROLLBACK",
            "runtime",
            0.95,
            "Run was cancelled with checkpoint rollback.",
            [{"seq": None, "event_type": "run.rollback", "summary": error or "rollback"}],
            "Inspect the pre-run checkpoint and the user cancel action that requested rollback.",
        )

    if status == "interrupted":
        return _result(
            "USER_INTERRUPTED",
            "runtime",
            0.9,
            "Run was interrupted before normal completion.",
            [{"seq": None, "event_type": "run.interrupted", "summary": error or "interrupted"}],
            "Check whether the user stopped the run or the SSE connection cancelled execution.",
        )

    guardrail = _find(timeline, lambda item: item.get("phase") == "middleware" and ("guardrail" in str(item.get("event_type")) or "guardrail" in str(item.get("component")).lower()))
    if guardrail is not None:
        return _result("GUARDRAIL_DENIED", "middleware", 0.9, "A guardrail policy denied a tool call.", [_evidence(guardrail)], "Review the guardrail policy and the denied tool arguments.")

    loop = _find(timeline, lambda item: "loop" in str(item.get("event_type")).lower() or "loop" in str(item.get("summary")).lower())
    if loop is not None:
        return _result("LOOP_DETECTED", "middleware", 0.88, "Loop detection stopped repeated Agent behavior.", [_evidence(loop)], "Inspect repeated tool calls and tighten prompt or tool-selection constraints.")

    subagent_timeout = _find(timeline, lambda item: item.get("phase") == "subagent" and "timeout" in str(item.get("summary")).lower() or "timed out" in str(item.get("summary")).lower())
    if subagent_timeout is not None:
        return _result("SUBAGENT_TIMEOUT", "subagent", 0.87, "Subagent task timed out before completion.", [_evidence(subagent_timeout)], "Inspect subagent prompt complexity, timeout settings, and delegated tool behavior.")

    subagent_error = _find(timeline, lambda item: item.get("phase") == "subagent" and item.get("status") == "error")
    if subagent_error is not None:
        return _result("SUBAGENT_ERROR", "subagent", 0.82, "Subagent failed during delegated task execution.", [_evidence(subagent_error)], "Inspect the subagent event and parent task tool call.")

    tool_error = _find(timeline, lambda item: item.get("phase") == "tool" and item.get("status") == "error")
    if tool_error is not None:
        return _result("TOOL_ERROR", "tool", 0.8, "Tool execution failed during the run.", [_evidence(tool_error)], "Inspect tool arguments, sandbox path mapping, and tool output.")

    model_error = _find(timeline, lambda item: item.get("phase") == "model" and item.get("status") == "error")
    if model_error is not None:
        return _result("MODEL_ERROR", "model", 0.78, "Model invocation failed or returned an error fallback.", [_evidence(model_error)], "Inspect provider configuration, model availability, and request payload.")

    if status == "error":
        return _result(
            "UNKNOWN_RUNTIME_ERROR",
            "runtime",
            0.4,
            "Run failed without a more specific diagnostic signal.",
            [{"seq": None, "event_type": "run.error", "summary": error or "unknown runtime error"}],
            "Inspect raw run events and server logs for this run_id.",
        )

    return _result("NONE", "runtime", 0.8, "No failure was detected.", [], "No action required.")
```

- [ ] **Step 4: Fix timeout predicate precedence**

Before running tests, edit the `subagent_timeout` predicate in `attribute_failure()` to keep boolean precedence explicit:

```python
    subagent_timeout = _find(
        timeline,
        lambda item: item.get("phase") == "subagent"
        and ("timeout" in str(item.get("summary")).lower() or "timed out" in str(item.get("summary")).lower()),
    )
```

- [ ] **Step 5: Export attribution**

Modify `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`:

```python
from .attribution import attribute_failure
from .metrics import build_metrics
from .timeline import build_timeline, normalize_event

__all__ = [
    "attribute_failure",
    "build_metrics",
    "build_timeline",
    "normalize_event",
]
```

- [ ] **Step 6: Run attribution tests and verify they pass**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_runlens_attribution.py tests/test_runlens_metrics.py tests/test_runlens_timeline.py -q
```

Expected: all tests pass.

- [ ] **Step 7: Commit attribution engine**

```powershell
git add backend/packages/harness/deerflow/runtime/diagnostics backend/tests/test_runlens_attribution.py
git commit -m "feat(runlens): classify agent run failures"
```

---

### Task 4: Diagnostics Service And Thread Run API

**Files:**
- Create: `backend/packages/harness/deerflow/runtime/diagnostics/service.py`
- Modify: `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`
- Modify: `backend/app/gateway/routers/thread_runs.py`
- Create: `backend/tests/test_thread_run_diagnostics_api.py`

- [ ] **Step 1: Write failing API tests**

Create `backend/tests/test_thread_run_diagnostics_api.py`:

```python
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from _router_auth_helpers import make_authed_test_app
from fastapi.testclient import TestClient

from app.gateway.routers import thread_runs
from deerflow.runtime import RunStatus


def _make_app(run_manager=None, event_store=None):
    app = make_authed_test_app()
    app.include_router(thread_runs.router)
    if run_manager is not None:
        app.state.run_manager = run_manager
    if event_store is not None:
        app.state.run_event_store = event_store
    app.state.feedback_repo = MagicMock()
    return app


def _record(status=RunStatus.error, error="boom"):
    return SimpleNamespace(
        run_id="run-1",
        thread_id="thread-1",
        status=status,
        error=error,
        created_at="2026-07-06T00:00:00+00:00",
        updated_at="2026-07-06T00:00:02+00:00",
        total_input_tokens=1,
        total_output_tokens=2,
        total_tokens=3,
        llm_call_count=1,
        lead_agent_tokens=3,
        subagent_tokens=0,
        middleware_tokens=0,
        message_count=2,
        abort_action="interrupt",
    )


def _run_manager(record):
    manager = MagicMock()
    manager.get = AsyncMock(return_value=record)
    return manager


def _event_store(events):
    store = MagicMock()
    store.list_events = AsyncMock(return_value=events)
    return store


def test_timeline_endpoint_returns_normalized_events():
    events = [
        {
            "thread_id": "thread-1",
            "run_id": "run-1",
            "seq": 1,
            "event_type": "llm.ai.response",
            "category": "message",
            "content": {"type": "ai", "content": "hello"},
            "metadata": {"latency_ms": 10},
            "created_at": "2026-07-06T00:00:01+00:00",
        }
    ]
    app = _make_app(_run_manager(_record()), _event_store(events))

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-1/runs/run-1/timeline")

    assert response.status_code == 200
    body = response.json()
    assert body["thread_id"] == "thread-1"
    assert body["run_id"] == "run-1"
    assert body["count"] == 1
    assert body["events"][0]["phase"] == "model"


def test_diagnostics_endpoint_returns_metrics_and_failure():
    events = [
        {
            "thread_id": "thread-1",
            "run_id": "run-1",
            "seq": 1,
            "event_type": "tool.error",
            "category": "trace",
            "content": "exit code 1",
            "metadata": {"tool_name": "bash"},
            "created_at": "2026-07-06T00:00:01+00:00",
        }
    ]
    app = _make_app(_run_manager(_record()), _event_store(events))

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-1/runs/run-1/diagnostics")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "error"
    assert body["timeline"]["count"] == 1
    assert body["metrics"]["total_tokens"] == 3
    assert body["failure"]["category"] == "TOOL_ERROR"


def test_diagnostics_returns_404_for_missing_run():
    app = _make_app(_run_manager(None), _event_store([]))

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-1/runs/missing/diagnostics")

    assert response.status_code == 404


def test_diagnostics_returns_404_when_run_belongs_to_different_thread():
    record = _record()
    record.thread_id = "other-thread"
    app = _make_app(_run_manager(record), _event_store([]))

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-1/runs/run-1/diagnostics")

    assert response.status_code == 404
```

- [ ] **Step 2: Run API tests and verify they fail**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_thread_run_diagnostics_api.py -q
```

Expected: fail with 404 because endpoints do not exist.

- [ ] **Step 3: Add diagnostics service**

Create `backend/packages/harness/deerflow/runtime/diagnostics/service.py`:

```python
from __future__ import annotations

from typing import Any

from .attribution import attribute_failure
from .metrics import build_metrics
from .timeline import build_timeline


def build_timeline_response(*, thread_id: str, run_id: str, events: list[dict[str, Any]]) -> dict[str, Any]:
    timeline = build_timeline(events)
    return {
        "thread_id": thread_id,
        "run_id": run_id,
        "events": timeline,
        "count": len(timeline),
    }


def build_diagnostics_response(*, thread_id: str, run_id: str, record: Any | None, events: list[dict[str, Any]]) -> dict[str, Any]:
    timeline = build_timeline(events)
    failure = attribute_failure(record, timeline)
    metrics = build_metrics(record, timeline, failure_category=failure["category"])
    status = metrics["final_status"]
    return {
        "thread_id": thread_id,
        "run_id": run_id,
        "status": status,
        "timeline": {"count": len(timeline)},
        "metrics": metrics,
        "failure": failure,
    }
```

- [ ] **Step 4: Export service functions**

Modify `backend/packages/harness/deerflow/runtime/diagnostics/__init__.py`:

```python
from .attribution import attribute_failure
from .metrics import build_metrics
from .service import build_diagnostics_response, build_timeline_response
from .timeline import build_timeline, normalize_event

__all__ = [
    "attribute_failure",
    "build_diagnostics_response",
    "build_metrics",
    "build_timeline",
    "build_timeline_response",
    "normalize_event",
]
```

- [ ] **Step 5: Add thread run API endpoints**

Modify `backend/app/gateway/routers/thread_runs.py`:

Add imports near the existing runtime import:

```python
from deerflow.runtime.diagnostics import build_diagnostics_response, build_timeline_response
```

Add helper after `_record_to_response()`:

```python
async def _get_run_or_404(thread_id: str, run_id: str, request: Request) -> RunRecord:
    run_mgr = get_run_manager(request)
    user_id = await get_current_user(request)
    record = await run_mgr.get(run_id, user_id=user_id)
    if record is None or record.thread_id != thread_id:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return record
```

Change the existing `get_run()` endpoint body to reuse the helper:

```python
    record = await _get_run_or_404(thread_id, run_id, request)
    return _record_to_response(record)
```

Add endpoints after `list_run_events()`:

```python
@router.get("/{thread_id}/runs/{run_id}/timeline")
@require_permission("runs", "read", owner_check=True)
async def get_run_timeline(
    thread_id: str,
    run_id: str,
    request: Request,
    limit: int = Query(default=2000, le=5000, ge=1),
) -> dict:
    """Return a normalized RunLens execution timeline for a run."""
    await _get_run_or_404(thread_id, run_id, request)
    event_store = get_run_event_store(request)
    events = await event_store.list_events(thread_id, run_id, limit=limit)
    return build_timeline_response(thread_id=thread_id, run_id=run_id, events=events)


@router.get("/{thread_id}/runs/{run_id}/diagnostics")
@require_permission("runs", "read", owner_check=True)
async def get_run_diagnostics(
    thread_id: str,
    run_id: str,
    request: Request,
    limit: int = Query(default=2000, le=5000, ge=1),
) -> dict:
    """Return RunLens timeline summary, health metrics, and failure attribution."""
    record = await _get_run_or_404(thread_id, run_id, request)
    event_store = get_run_event_store(request)
    events = await event_store.list_events(thread_id, run_id, limit=limit)
    return build_diagnostics_response(thread_id=thread_id, run_id=run_id, record=record, events=events)
```

- [ ] **Step 6: Run API tests and verify they pass**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_thread_run_diagnostics_api.py tests/test_thread_run_messages_pagination.py -q
```

Expected: tests pass, including existing run message pagination tests.

- [ ] **Step 7: Run all RunLens unit tests**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_runlens_timeline.py tests/test_runlens_metrics.py tests/test_runlens_attribution.py tests/test_thread_run_diagnostics_api.py -q
```

Expected: all tests pass.

- [ ] **Step 8: Commit API endpoints**

```powershell
git add backend/packages/harness/deerflow/runtime/diagnostics backend/app/gateway/routers/thread_runs.py backend/tests/test_thread_run_diagnostics_api.py
git commit -m "feat(runlens): expose run diagnostics endpoints"
```

---

### Task 5: RunJournal Tool Event Instrumentation

**Files:**
- Modify: `backend/packages/harness/deerflow/runtime/journal.py`
- Create: `backend/tests/test_run_journal_tool_events.py`

- [ ] **Step 1: Write failing RunJournal tests**

Create `backend/tests/test_run_journal_tool_events.py`:

```python
from __future__ import annotations

from uuid import uuid4

import pytest
from langchain_core.messages import ToolMessage

from deerflow.runtime.events.store.memory import MemoryRunEventStore
from deerflow.runtime.journal import RunJournal


@pytest.mark.anyio
async def test_run_journal_records_tool_start_and_end_events():
    store = MemoryRunEventStore()
    journal = RunJournal("run-1", "thread-1", store, flush_threshold=1)
    tool_run_id = uuid4()

    journal.on_tool_start({"name": "bash"}, "echo hi", run_id=tool_run_id, inputs={"command": "echo hi"})
    journal.on_tool_end(ToolMessage(content="hi", tool_call_id="tc-1", name="bash"), run_id=tool_run_id)
    await journal.flush()

    events = await store.list_events("thread-1", "run-1")
    event_types = [event["event_type"] for event in events]
    assert "tool.start" in event_types
    assert "tool.end" in event_types
    start = next(event for event in events if event["event_type"] == "tool.start")
    end = next(event for event in events if event["event_type"] == "tool.end")
    assert start["metadata"]["tool_name"] == "bash"
    assert start["metadata"]["tool_call_id"] == str(tool_run_id)
    assert end["metadata"]["status"] == "success"
    assert isinstance(end["metadata"]["duration_ms"], int)


@pytest.mark.anyio
async def test_run_journal_records_tool_error_event():
    store = MemoryRunEventStore()
    journal = RunJournal("run-1", "thread-1", store, flush_threshold=1)
    tool_run_id = uuid4()

    journal.on_tool_start({"name": "bash"}, "bad", run_id=tool_run_id, inputs={"command": "bad"})
    journal.on_tool_error(RuntimeError("boom"), run_id=tool_run_id)
    await journal.flush()

    events = await store.list_events("thread-1", "run-1")
    error = next(event for event in events if event["event_type"] == "tool.error")
    assert error["content"] == "boom"
    assert error["metadata"]["status"] == "error"
    assert error["metadata"]["error_type"] == "RuntimeError"
```

- [ ] **Step 2: Run journal tests and verify they fail**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_run_journal_tool_events.py -q
```

Expected: fail because `tool.start`, `tool.end`, and `tool.error` trace events are not emitted.

- [ ] **Step 3: Add tool latency state to RunJournal**

Modify `backend/packages/harness/deerflow/runtime/journal.py`.

In `RunJournal.__init__`, after `_llm_start_times`:

```python
        # Tool latency and metadata tracking
        self._tool_start_times: dict[str, float] = {}
        self._tool_names: dict[str, str] = {}
```

- [ ] **Step 4: Replace `on_tool_start` with event emission**

Replace the existing `on_tool_start()` body:

```python
    def on_tool_start(self, serialized, input_str, *, run_id, parent_run_id=None, tags=None, metadata=None, inputs=None, **kwargs):
        """Record tool start so RunLens can reconstruct tool execution spans."""
        rid = str(run_id)
        tool_name = ""
        if isinstance(serialized, dict):
            tool_name = str(serialized.get("name") or serialized.get("id") or "")
        if not tool_name and isinstance(metadata, dict):
            tool_name = str(metadata.get("tool_name") or "")
        if not tool_name:
            tool_name = "tool"

        self._tool_start_times[rid] = time.monotonic()
        self._tool_names[rid] = tool_name
        self._put(
            event_type="tool.start",
            category="trace",
            content={"name": tool_name, "input": input_str},
            metadata={
                "tool_name": tool_name,
                "tool_call_id": rid,
                "parent_run_id": str(parent_run_id) if parent_run_id else None,
                "inputs": inputs or {},
                "status": "running",
            },
        )
        logger.debug("Tool start for node %s, tool_call_id=%s, tags=%s", run_id, rid, tags)
```

- [ ] **Step 5: Extend `on_tool_end` with success span**

At the top of `on_tool_end()`, before handling `ToolMessage`, add:

```python
        rid = str(run_id)
        start = self._tool_start_times.pop(rid, None)
        duration_ms = int((time.monotonic() - start) * 1000) if start else None
        tool_name = self._tool_names.pop(rid, None)
```

Inside the `try` block, before the current `if isinstance(output, ToolMessage):`, add:

```python
            if isinstance(output, ToolMessage):
                tool_name = tool_name or output.name or "tool"
            self._put(
                event_type="tool.end",
                category="trace",
                content={"name": tool_name or "tool"},
                metadata={
                    "tool_name": tool_name or "tool",
                    "tool_call_id": rid,
                    "duration_ms": duration_ms,
                    "status": "success",
                },
            )
```

Keep the existing `llm.tool.result` message recording logic after this new trace event.

- [ ] **Step 6: Add `on_tool_error`**

Add this method after `on_tool_end()`:

```python
    def on_tool_error(self, error: BaseException, *, run_id, parent_run_id=None, **kwargs: Any) -> None:
        rid = str(run_id)
        start = self._tool_start_times.pop(rid, None)
        duration_ms = int((time.monotonic() - start) * 1000) if start else None
        tool_name = self._tool_names.pop(rid, "tool")
        self._put(
            event_type="tool.error",
            category="trace",
            content=str(error),
            metadata={
                "tool_name": tool_name,
                "tool_call_id": rid,
                "parent_run_id": str(parent_run_id) if parent_run_id else None,
                "duration_ms": duration_ms,
                "status": "error",
                "error_type": type(error).__name__,
            },
        )
```

- [ ] **Step 7: Run journal tests and verify they pass**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_run_journal_tool_events.py tests/test_runlens_timeline.py -q
```

Expected: tests pass and timeline maps new tool events to `phase="tool"`.

- [ ] **Step 8: Run a focused journal regression set**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_run_journal.py tests/test_run_event_store.py tests/test_tool_error_handling_middleware.py -q
```

Expected: pass. If `tests/test_run_journal.py` does not exist in this checkout, run the two existing files and note the missing file in the implementation summary.

- [ ] **Step 9: Commit tool instrumentation**

```powershell
git add backend/packages/harness/deerflow/runtime/journal.py backend/tests/test_run_journal_tool_events.py
git commit -m "feat(runlens): record tool execution events"
```

---

### Task 6: Documentation And Final Verification

**Files:**
- Create: `backend/docs/RUNLENS_AGENTOPS.md`
- Modify: `backend/docs/README.md`
- Modify: `backend/CLAUDE.md`

- [ ] **Step 1: Add developer docs**

Create `backend/docs/RUNLENS_AGENTOPS.md`:

```markdown
# RunLens AgentOps

RunLens AgentOps is a backend diagnostic layer for DeerFlow Agent runs. It converts persisted run events into a normalized timeline, aggregates run health metrics, and classifies failures with evidence.

## Endpoints

```text
GET /api/threads/{thread_id}/runs/{run_id}/timeline
GET /api/threads/{thread_id}/runs/{run_id}/diagnostics
```

## Timeline

The timeline endpoint returns ordered runtime events:

```json
{
  "thread_id": "thread-1",
  "run_id": "run-1",
  "count": 2,
  "events": [
    {
      "seq": 1,
      "phase": "model",
      "event_type": "llm.ai.response",
      "component": "lead_agent",
      "status": "success",
      "summary": "hello"
    }
  ]
}
```

## Diagnostics

The diagnostics endpoint returns:

- timeline event count
- run health metrics
- failure attribution category
- evidence and suggested action

Failure categories include `MODEL_ERROR`, `TOOL_ERROR`, `SUBAGENT_TIMEOUT`, `SUBAGENT_ERROR`, `GUARDRAIL_DENIED`, `LOOP_DETECTED`, `USER_INTERRUPTED`, `CHECKPOINT_ROLLBACK`, `UNKNOWN_RUNTIME_ERROR`, and `NONE`.

## Design Notes

RunLens diagnoses from append-only run events instead of checkpoint messages. Checkpoints can be compressed or rewritten by middleware, while event streams preserve runtime evidence for debugging and regression tests.
```

- [ ] **Step 2: Link docs**

Modify `backend/docs/README.md` Feature Documentation table to add:

```markdown
| [RUNLENS_AGENTOPS.md](RUNLENS_AGENTOPS.md) | Run timeline, health metrics, and failure attribution |
```

- [ ] **Step 3: Update backend developer guide**

Modify `backend/CLAUDE.md` under the Runtime or Documentation sections:

```markdown
### RunLens AgentOps Diagnostics

RunLens diagnostics live under `packages/harness/deerflow/runtime/diagnostics/` and are exposed through `GET /api/threads/{thread_id}/runs/{run_id}/timeline` and `/diagnostics`. The module reads append-only `RunEventStore` rows, normalizes them into timeline phases, aggregates run health metrics, and classifies failures. Keep diagnostics read-only: they must not mutate run state, checkpoints, or event rows.
```

- [ ] **Step 4: Run documentation grep checks**

Run:

```powershell
rg -n "RunLens|diagnostics|timeline" backend/docs backend/CLAUDE.md
```

Expected: new docs and CLAUDE entry appear.

- [ ] **Step 5: Run all targeted RunLens tests**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_runlens_timeline.py tests/test_runlens_metrics.py tests/test_runlens_attribution.py tests/test_thread_run_diagnostics_api.py tests/test_run_journal_tool_events.py -q
```

Expected: all tests pass.

- [ ] **Step 6: Run adjacent regression tests**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_thread_run_messages_pagination.py tests/test_thread_token_usage.py tests/test_run_event_store.py tests/test_run_manager.py tests/test_tool_error_handling_middleware.py tests/test_guardrail_middleware.py -q
```

Expected: all tests pass.

- [ ] **Step 7: Run lint on touched files**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run ruff check packages/harness/deerflow/runtime/diagnostics packages/harness/deerflow/runtime/journal.py app/gateway/routers/thread_runs.py tests/test_runlens_timeline.py tests/test_runlens_metrics.py tests/test_runlens_attribution.py tests/test_thread_run_diagnostics_api.py tests/test_run_journal_tool_events.py
```

Expected: no lint errors.

- [ ] **Step 8: Review final diff**

Run:

```powershell
git diff -- backend/packages/harness/deerflow/runtime/diagnostics backend/packages/harness/deerflow/runtime/journal.py backend/app/gateway/routers/thread_runs.py backend/tests backend/docs backend/CLAUDE.md
```

Expected: diff only contains RunLens diagnostics, tool event instrumentation, tests, and docs.

- [ ] **Step 9: Commit docs and verification updates**

```powershell
git add backend/docs/RUNLENS_AGENTOPS.md backend/docs/README.md backend/CLAUDE.md
git commit -m "docs(runlens): document agent diagnostics"
```

---

## Self-Review Checklist

- [ ] Spec coverage: timeline, metrics, attribution, API, tests, docs, and resume-facing story are represented.
- [ ] No incomplete instructions remain in the plan.
- [ ] The harness/app boundary is preserved: diagnostics code lives in `deerflow.runtime.diagnostics`, while FastAPI wiring stays in `app.gateway.routers.thread_runs`.
- [ ] API endpoints are read-only and do not mutate checkpoints, run records, or event rows.
- [ ] Failure attribution remains deterministic and evidence-based.
- [ ] Existing message and token endpoints keep their current behavior.
- [ ] RunJournal instrumentation adds lightweight trace events without removing existing message events.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-07-06-runlens-agentops.md`. Two execution options:

1. **Subagent-Driven (recommended)** - Dispatch a fresh subagent per task, review between tasks, fast iteration.
2. **Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints.

Choose one before implementation starts.
