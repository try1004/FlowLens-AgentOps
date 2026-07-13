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
        {
            "phase": "model",
            "event_type": "llm.ai.response",
            "status": "success",
            "metadata": {"usage": {"total_tokens": 999}},
            "timestamp": "2026-07-06T00:00:01+00:00",
        },
    ]

    metrics = build_metrics(_record(), timeline, failure_category="NONE")

    assert metrics["total_input_tokens"] == 10
    assert metrics["total_output_tokens"] == 15
    assert metrics["total_tokens"] == 25
    assert metrics["llm_call_count"] == 2
    assert metrics["final_status"] == "success"


def test_metrics_counts_tools_subagents_errors_and_rollback():
    timeline = [
        {
            "phase": "tool",
            "event_type": "tool.start",
            "status": "running",
            "timestamp": "2026-07-06T00:00:01+00:00",
            "metadata": {"tool_name": "bash"},
        },
        {
            "phase": "tool",
            "event_type": "tool.error",
            "status": "error",
            "timestamp": "2026-07-06T00:00:02+00:00",
            "metadata": {"tool_name": "bash"},
        },
        {
            "phase": "tool",
            "event_type": "tool.start",
            "status": "running",
            "timestamp": "2026-07-06T00:00:03+00:00",
            "metadata": {"tool_name": "task"},
        },
        {
            "phase": "tool",
            "event_type": "tool.start",
            "status": "running",
            "component": "task",
            "timestamp": "2026-07-06T00:00:03.500000+00:00",
            "metadata": {"tool_name": "delegate"},
        },
        {
            "phase": "subagent",
            "event_type": "subagent.error",
            "status": "error",
            "timestamp": "2026-07-06T00:00:04+00:00",
            "metadata": {},
        },
    ]

    metrics = build_metrics(
        _record(status=SimpleNamespace(value="error"), abort_action="rollback"),
        timeline,
        failure_category="CHECKPOINT_ROLLBACK",
    )

    assert metrics["tool_call_count"] == 3
    assert metrics["tool_error_count"] == 1
    assert metrics["subagent_count"] == 1
    assert metrics["subagent_error_count"] == 1
    assert metrics["rollback_performed"] is True
    assert metrics["failure_category"] == "CHECKPOINT_ROLLBACK"


def test_metrics_handles_missing_record():
    metrics = build_metrics(None, [], failure_category="UNKNOWN_RUNTIME_ERROR")

    assert metrics["final_status"] == "unknown"
    assert metrics["total_tokens"] == 0
    assert metrics["failure_category"] == "UNKNOWN_RUNTIME_ERROR"


def test_metrics_computes_duration_and_first_event_latency():
    timeline = [
        {
            "phase": "runtime",
            "event_type": "run.start",
            "status": "running",
            "timestamp": "2026-07-06T00:00:01.500000+00:00",
            "metadata": {},
        },
    ]

    metrics = build_metrics(_record(), timeline, failure_category="NONE")

    assert metrics["duration_ms"] == 3000
    assert metrics["first_event_latency_ms"] == 1500


def test_metrics_returns_none_for_invalid_duration_inputs():
    timeline = [
        {
            "phase": "runtime",
            "event_type": "run.start",
            "status": "running",
            "timestamp": "not-a-date",
            "metadata": {},
        },
    ]

    metrics = build_metrics(_record(created_at="also-not-a-date"), timeline, failure_category="NONE")

    assert metrics["duration_ms"] is None
    assert metrics["first_event_latency_ms"] is None


def test_metrics_deduplicate_spans_and_task_subagent_pair():
    timeline = [
        {
            "seq": 1,
            "phase": "tool",
            "event_type": "tool.start",
            "component": "task",
            "span_id": "task-1",
            "status": "running",
            "metadata": {},
        },
        {
            "seq": 2,
            "phase": "subagent",
            "event_type": "subagent.start",
            "component": "researcher",
            "span_id": "sub-1",
            "parent_span_id": "task-1",
            "status": "running",
            "metadata": {},
        },
        {
            "seq": 3,
            "phase": "subagent",
            "event_type": "subagent.end",
            "component": "researcher",
            "span_id": "sub-1",
            "parent_span_id": "task-1",
            "status": "success",
            "metadata": {},
        },
    ]

    metrics = build_metrics(
        None,
        timeline,
        failure_category="NONE",
        data_completeness="complete",
    )

    assert metrics["subagent_count"] == 1
    assert metrics["tool_call_count"] == 1
    assert metrics["data_completeness"] == "complete"


def test_metrics_deduplicate_repeated_error_for_same_span():
    timeline = [
        {"seq": 1, "phase": "tool", "event_type": "tool.error", "span_id": "tool-1", "status": "error"},
        {"seq": 2, "phase": "tool", "event_type": "tool.error", "span_id": "tool-1", "status": "error"},
    ]

    metrics = build_metrics(None, timeline, failure_category="TOOL_ERROR")

    assert metrics["tool_error_count"] == 1
    assert metrics["errors"] == 1
