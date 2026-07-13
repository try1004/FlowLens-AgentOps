"""Tests for FlowLens diagnostics endpoints on thread runs."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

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
    app = _make_app(event_store=event_store, run_manager=_make_run_manager())

    with TestClient(app) as client:
        response = client.get("/api/threads/thread-diag/runs/run-diag/timeline")

    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] == "run-diag"
    assert body["thread_id"] == "thread-diag"
    assert body["timeline"][0]["phase"] == "tool"
    assert body["timeline"][1]["status"] == "error"
    event_store.list_events.assert_awaited_once_with("thread-diag", "run-diag", limit=2000)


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
    event_store.list_events.assert_awaited_once_with("thread-diag", "run-diag", limit=25)


def test_diagnostics_returns_404_for_wrong_thread():
    app = _make_app(event_store=_make_event_store([]), run_manager=_make_run_manager())

    with TestClient(app) as client:
        response = client.get("/api/threads/other-thread/runs/run-diag/diagnostics")

    assert response.status_code == 404
    assert "run-diag" in response.json()["detail"]
