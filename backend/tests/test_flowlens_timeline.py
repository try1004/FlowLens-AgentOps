from deerflow.runtime.diagnostics import models
from deerflow.runtime.diagnostics import timeline as timeline_module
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


def test_timeline_item_exposes_span_links_and_malformed_flag():
    item = models.TimelineItem(
        seq=7,
        timestamp="2026-07-13T00:00:00Z",
        phase="mcp",
        event_type="mcp.tool.error",
        component="github.search_code",
        status="error",
        summary="timeout",
        duration_ms=5000,
        span_id="mcp-7",
        parent_span_id="tool-4",
        malformed=False,
        metadata={},
    ).as_dict()

    assert item["span_id"] == "mcp-7"
    assert item["parent_span_id"] == "tool-4"
    assert item["malformed"] is False


def test_timeline_page_serializes_completeness_and_warnings():
    assert hasattr(models, "DiagnosticWarning")
    assert hasattr(models, "TimelinePage")
    warning = models.DiagnosticWarning(code="malformed_metadata", message="Metadata was not an object.", seq=7)
    page = models.TimelinePage(
        items=(),
        has_more=True,
        next_after_seq=7,
        data_completeness="partial",
        warnings=(warning,),
    ).as_dict()

    assert page == {
        "items": [],
        "has_more": True,
        "next_after_seq": 7,
        "data_completeness": "partial",
        "warnings": [{"code": "malformed_metadata", "message": "Metadata was not an object.", "seq": 7}],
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
        _event(
            2,
            "llm.ai.response",
            "message",
            {"type": "ai", "content": "hello"},
            {"latency_ms": 120, "usage": {"total_tokens": 9}},
        ),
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


def test_timeline_preserves_subagent_model_caller_component():
    events = [
        _event(
            1,
            "llm.ai.response",
            "message",
            {"type": "ai", "content": "found source"},
            {"caller": "subagent:research"},
        )
    ]

    timeline = build_timeline(events)

    assert timeline[0]["component"] == "subagent:research"


def test_timeline_preserves_middleware_model_caller_component():
    events = [
        _event(
            1,
            "llm.ai.response",
            "message",
            {"type": "ai", "content": "summary"},
            {"caller": "middleware:summarize"},
        )
    ]

    timeline = build_timeline(events)

    assert timeline[0]["component"] == "middleware:summarize"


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
    assert timeline[0]["malformed"] is True


def test_timeline_maps_mcp_memory_and_span_metadata():
    items = build_timeline(
        [
            _event(
                1,
                "mcp.tool.start",
                "trace",
                metadata={
                    "server_name": "github",
                    "tool_name": "search_code",
                    "span_id": "m1",
                    "parent_span_id": "tool-1",
                },
            ),
            _event(
                2,
                "memory.inject.end",
                "trace",
                metadata={"memory_chars": 120, "status": "success"},
            ),
        ]
    )

    assert [item["phase"] for item in items] == ["mcp", "memory"]
    assert items[0]["component"] == "github.search_code"
    assert items[0]["span_id"] == "m1"
    assert items[0]["parent_span_id"] == "tool-1"
    assert items[1]["component"] == "memory"


def test_paginate_timeline_returns_cursor_and_partial_state():
    assert hasattr(timeline_module, "paginate_timeline")

    page = timeline_module.paginate_timeline([{"seq": 1}, {"seq": 2}, {"seq": 3}], limit=2, after_seq=None)

    assert [item["seq"] for item in page["items"]] == [1, 2]
    assert page["has_more"] is True
    assert page["next_after_seq"] == 2
    assert page["data_completeness"] == "partial"
