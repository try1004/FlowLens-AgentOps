"""Tests for FlowLens diagnostics endpoints on thread runs."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import ANY, AsyncMock, MagicMock

from _router_auth_helpers import make_authed_test_app
from fastapi.testclient import TestClient

from app.gateway.routers import thread_runs


def _make_app(event_store=None, run_manager=None):
    app = make_authed_test_app()
    app.include_router(thread_runs.router)

    if event_store is not None:
        app.state.run_event_store = event_store
    if run_manager is not None:
        app.state.run_manager = run_manager

    return app


def _make_event_store(events: list[dict]):
    store = MagicMock()
    store.list_events = AsyncMock(return_value=events)
    return store


def _make_run_manager(*, status: str = "error"):
    manager = MagicMock()
    manager.get = AsyncMock(
        return_value=SimpleNamespace(
            run_id="run-diag",
            thread_id="thread-diag",
            status=status,
            created_at="2026-01-01T00:00:00+00:00",
            updated_at="2026-01-01T00:00:02+00:00",
            abort_action="interrupt",
            error="tool failed",
            total_tokens=321,
            llm_call_count=1,
        )
    )
    return manager


def _tool_error_events() -> list[dict]:
    return [
        {
            "seq": 1,
            "event_type": "tool.start",
            "category": "tool",
            "content": {"name": "web_search"},
            "metadata": {"tool_name": "web_search"},
            "created_at": "2026-01-01T00:00:01+00:00",
        },
        {
            "seq": 2,
            "event_type": "tool.error",
            "category": "error",
            "content": "network denied",
            "metadata": {"tool_name": "web_search"},
            "created_at": "2026-01-01T00:00:02+00:00",
        },
    ]


def test_run_timeline_returns_normalized_events():
    event_store = _make_event_store(_tool_error_events())
    run_manager = _make_run_manager()
    app = _make_app(
        event_store=event_store,
        run_manager=run_manager,
    )

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-diag/runs/run-diag/timeline")

    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] == "run-diag"
    assert body["thread_id"] == "thread-diag"
    assert body["timeline"][0]["phase"] == "tool"
    assert body["timeline"][1]["status"] == "error"
    event_store.list_events.assert_awaited_once_with("thread-diag", "run-diag", limit=201)
    run_manager.get.assert_awaited_once_with(
        "run-diag",
        user_id=ANY,
        tenant_id="default",
    )


def test_run_diagnostics_returns_metrics_and_failure_attribution():
    event_store = _make_event_store(_tool_error_events())
    app = _make_app(event_store=event_store, run_manager=_make_run_manager())

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-diag/runs/run-diag/diagnostics?limit=25")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "error"
    assert body["metrics"]["total_events"] == 2
    assert body["metrics"]["tool_error_count"] == 1
    assert body["metrics"]["total_tokens"] == 321
    assert body["failure_attribution"]["category"] == "TOOL_ERROR"
    assert body["timeline"][1]["summary"] == "network denied"
    event_store.list_events.assert_awaited_once_with("thread-diag", "run-diag", limit=26)


def test_diagnostics_returns_404_for_wrong_thread():
    app = _make_app(event_store=_make_event_store([]), run_manager=_make_run_manager())

    with TestClient(app) as client:
        response = client.get("/api/threads/other-thread/runs/run-diag/diagnostics")

    assert response.status_code == 404
    assert "run-diag" in response.json()["detail"]


def test_timeline_supports_cursor_and_reports_partial():
    events = [
        {
            "seq": seq,
            "event_type": "tool.start",
            "category": "trace",
            "content": {"name": "bash"},
            "metadata": {"tool_name": "bash", "span_id": f"tool-{seq}"},
            "created_at": f"2026-01-01T00:00:{seq:02d}+00:00",
        }
        for seq in (11, 12, 13)
    ]
    event_store = _make_event_store(events)
    app = _make_app(event_store=event_store, run_manager=_make_run_manager())

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-diag/runs/run-diag/timeline?limit=2&after_seq=10")

    assert response.status_code == 200
    assert [item["seq"] for item in response.json()["items"]] == [11, 12]
    assert response.json()["data_completeness"] == "partial"
    assert response.json()["has_more"] is True
    assert response.json()["next_after_seq"] == 12
    event_store.list_events.assert_awaited_once_with("thread-diag", "run-diag", limit=3, after_seq=10)


def test_export_never_contains_credentials():
    events = _tool_error_events()
    events[1]["content"] = "Authorization: Bearer secret-token"
    events[1]["metadata"]["api_key"] = "sk-private-value"
    app = _make_app(event_store=_make_event_store(events), run_manager=_make_run_manager())

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-diag/runs/run-diag/diagnostics/export")

    assert response.status_code == 200
    assert "secret-token" not in response.text
    assert "sk-private-value" not in response.text
    assert response.headers["content-disposition"].endswith('filename="flowlens-run-diag.json"')


def test_diagnostics_degrades_when_event_store_is_unavailable():
    event_store = MagicMock()
    event_store.list_events = AsyncMock(side_effect=OSError("event database unavailable"))
    app = _make_app(event_store=event_store, run_manager=_make_run_manager())

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-diag/runs/run-diag/diagnostics")

    assert response.status_code == 200
    body = response.json()
    assert body["data_completeness"] == "degraded"
    assert body["metrics"]["total_tokens"] == 321
    assert body["warnings"][0]["code"] == "event_store_unavailable"


def test_timeline_reports_malformed_metadata_warning():
    events = [
        {
            "seq": 1,
            "event_type": "llm.ai.response",
            "category": "message",
            "content": "safe",
            "metadata": "broken",
            "created_at": "2026-01-01T00:00:01+00:00",
        }
    ]
    app = _make_app(event_store=_make_event_store(events), run_manager=_make_run_manager())

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-diag/runs/run-diag/timeline")

    assert response.status_code == 200
    assert response.json()["warnings"] == [{"code": "malformed_metadata", "message": "Event metadata was not an object.", "seq": 1}]


def test_explanation_endpoint_uses_injected_explainer():
    event_store = _make_event_store(_tool_error_events())
    explainer = SimpleNamespace(
        explain=AsyncMock(
            return_value={
                "status": "success",
                "summary": "The web search tool failed.",
                "model": "test-model",
                "generated_at": "2026-01-01T00:00:03+00:00",
                "primary_cause": "TOOL_ERROR",
            }
        )
    )
    app = _make_app(event_store=event_store, run_manager=_make_run_manager())
    app.state.flowlens_diagnostic_explainer = explainer

    with TestClient(app) as client:
        response = client.post(
            "/api/threads/thread-diag/runs/run-diag/explanation",
            json={"locale": "zh"},
        )

    assert response.status_code == 200
    assert response.json()["primary_cause"] == "TOOL_ERROR"
    assert explainer.explain.await_args.kwargs["locale"] == "zh"


def test_explanation_endpoint_returns_timestamp_when_model_is_unavailable(monkeypatch):
    event_store = _make_event_store(_tool_error_events())
    app = _make_app(event_store=event_store, run_manager=_make_run_manager())
    monkeypatch.setattr(
        thread_runs,
        "create_chat_model",
        MagicMock(side_effect=RuntimeError("model is not configured")),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/threads/thread-diag/runs/run-diag/explanation",
            json={"locale": "en"},
        )

    assert response.status_code == 200
    assert response.json()["status"] == "error"
    assert response.json()["generated_at"].endswith("+00:00")
    assert response.json()["primary_cause"] == "TOOL_ERROR"
