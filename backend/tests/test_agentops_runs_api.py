from __future__ import annotations

import importlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from _router_auth_helpers import make_authed_test_app
from fastapi.testclient import TestClient


def _agentops_module():
    try:
        return importlib.import_module("app.gateway.routers.agentops")
    except ModuleNotFoundError:
        pytest.fail("AgentOps run index router is not implemented")


def _record(run_id: str, created_at: str, *, status: str = "error"):
    return SimpleNamespace(
        run_id=run_id,
        thread_id=f"thread-{run_id}",
        status=SimpleNamespace(value=status),
        created_at=created_at,
        updated_at=created_at,
        model_name="test-model",
        total_tokens=10,
        llm_call_count=1,
        message_count=2,
    )


def test_agentops_runs_returns_current_user_rows_and_cursor():
    agentops = _agentops_module()
    manager = SimpleNamespace(
        list_recent=AsyncMock(
            return_value=[
                _record("r2", "2026-01-02T00:00:00+00:00"),
                _record("r1", "2026-01-01T00:00:00+00:00"),
            ]
        )
    )
    app = make_authed_test_app()
    app.state.run_manager = manager
    app.state.run_event_store = SimpleNamespace(list_events=AsyncMock(return_value=[]))
    app.include_router(agentops.router)

    with patch.object(agentops, "get_current_user", AsyncMock(return_value="user-1")):
        with TestClient(app) as client:
            response = client.get(
                "/api/agentops/runs"
                "?limit=1&status=error&thread_id=thread-r2"
            )

    assert response.status_code == 200
    body = response.json()
    assert [row["run_id"] for row in body["items"]] == ["r2"]
    assert body["has_more"] is True
    assert body["next_cursor"]
    assert body["items"][0]["diagnostic_category"] == "UNKNOWN_RUNTIME_ERROR"
    manager.list_recent.assert_awaited_once_with(
        user_id="user-1",
        tenant_id="default",
        thread_id="thread-r2",
        limit=2,
        cursor=None,
        status="error",
        started_after=None,
        started_before=None,
    )


def test_agentops_runs_rejects_malformed_cursor_before_store_access():
    agentops = _agentops_module()
    manager = SimpleNamespace(list_recent=AsyncMock(return_value=[]))
    app = make_authed_test_app()
    app.state.run_manager = manager
    app.include_router(agentops.router)

    with patch.object(agentops, "get_current_user", AsyncMock(return_value="user-1")):
        with TestClient(app) as client:
            response = client.get("/api/agentops/runs?cursor=not-base64")

    assert response.status_code == 422
    manager.list_recent.assert_not_awaited()


def test_agentops_runs_exposes_unrecovered_diagnostic_incidents():
    agentops = _agentops_module()
    manager = SimpleNamespace(
        list_recent=AsyncMock(
            return_value=[
                _record(
                    "run-incident",
                    "2026-01-02T00:00:00+00:00",
                    status="success",
                )
            ]
        )
    )
    event_store = SimpleNamespace(
        list_events=AsyncMock(
            return_value=[
                {
                    "seq": 6,
                    "event_type": "mcp.tool.error",
                    "category": "error",
                    "content": "ValueError",
                    "metadata": {
                        "server_name": "sqlite_analytics",
                        "tool_name": "schema_overview",
                    },
                    "created_at": "2026-01-02T00:00:01+00:00",
                }
            ]
        )
    )
    app = make_authed_test_app()
    app.state.run_manager = manager
    app.state.run_event_store = event_store
    app.include_router(agentops.router)

    with patch.object(agentops, "get_current_user", AsyncMock(return_value="user-1")):
        with TestClient(app) as client:
            response = client.get("/api/agentops/runs")

    assert response.status_code == 200
    assert response.json()["items"][0]["diagnostic_category"] == "MCP_TOOL_ERROR"
