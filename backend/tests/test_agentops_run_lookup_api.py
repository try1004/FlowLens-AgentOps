"""Owner-safe AgentOps run lookup contract tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from _router_auth_helpers import make_authed_test_app
from fastapi.testclient import TestClient

from app.gateway.routers import agentops


def _record():
    return SimpleNamespace(
        run_id="run-a",
        thread_id="thread-a",
        status=SimpleNamespace(value="error"),
        created_at="2026-01-01T00:00:00+00:00",
        updated_at="2026-01-01T00:00:02+00:00",
        model_name="test-model",
        total_tokens=120,
        llm_call_count=2,
        message_count=4,
    )


def _make_client(manager):
    app = make_authed_test_app()
    app.state.run_manager = manager
    app.include_router(agentops.router)
    return TestClient(app)


def test_run_lookup_returns_stable_mcp_summary():
    manager = SimpleNamespace(get=AsyncMock(return_value=_record()))

    with patch.object(
        agentops,
        "get_current_user",
        AsyncMock(return_value="user-a"),
    ):
        with _make_client(manager) as client:
            response = client.get("/api/agentops/runs/run-a")

    assert response.status_code == 200
    assert response.json() == {
        "run_id": "run-a",
        "thread_id": "thread-a",
        "status": "error",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:02+00:00",
        "model_name": "test-model",
        "total_tokens": 120,
        "llm_call_count": 2,
        "message_count": 4,
    }
    manager.get.assert_awaited_once_with(
        "run-a",
        user_id="user-a",
        tenant_id="default",
    )


def test_run_lookup_hides_inaccessible_run_as_not_found():
    manager = SimpleNamespace(get=AsyncMock(return_value=None))

    with patch.object(
        agentops,
        "get_current_user",
        AsyncMock(return_value="user-a"),
    ):
        with _make_client(manager) as client:
            response = client.get(
                "/api/agentops/runs/run-owned-by-tenant-b",
            )

    assert response.status_code == 404
    assert response.json()["detail"] == "Run not found"
