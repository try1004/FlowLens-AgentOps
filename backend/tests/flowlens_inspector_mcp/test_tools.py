"""Read-only FlowLens Inspector MCP tool contracts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import pytest
from flowlens_inspector_mcp.auth import PlatformTokenVerifier
from flowlens_inspector_mcp.server import FlowLensInspectorTools, require_scope
from mcp.server.auth.settings import AuthSettings


@dataclass
class FakeGatewayClient:
    runs: list[dict[str, Any]]

    async def health_check(self) -> dict[str, Any]:
        return {"gateway": "healthy", "data_source": "sqlite"}

    async def list_runs(self, **_: Any) -> dict[str, Any]:
        return {"items": self.runs, "has_more": False, "next_cursor": None}

    async def get_diagnostics(self, thread_id: str, run_id: str) -> dict[str, Any]:
        return {
            "run_id": run_id,
            "thread_id": thread_id,
            "metrics": {"duration_ms": 1200 if run_id == "run-a" else 900, "total_tokens": 200 if run_id == "run-a" else 150},
            "failure_attribution": {"primary_cause": "NONE"},
        }

    async def get_timeline(self, thread_id: str, run_id: str, **_: Any) -> dict[str, Any]:
        return {"run_id": run_id, "thread_id": thread_id, "items": [{"seq": 1, "event_type": "run.start"}], "has_more": False}


def test_health_check_returns_gateway_status() -> None:
    tools = FlowLensInspectorTools(FakeGatewayClient([]))

    result = asyncio.run(tools.health_check())

    assert result["schema_version"] == 1
    assert result["gateway"] == "healthy"


def test_list_runs_returns_only_gateway_authorized_results() -> None:
    tools = FlowLensInspectorTools(FakeGatewayClient([{"run_id": "run-a", "thread_id": "thread-a"}]))

    result = asyncio.run(tools.list_runs(limit=20))

    assert result["items"] == [{"run_id": "run-a", "thread_id": "thread-a"}]


def test_compare_runs_derives_deterministic_metric_delta() -> None:
    tools = FlowLensInspectorTools(FakeGatewayClient([]))

    result = asyncio.run(
        tools.compare_runs(
            base_run_id="run-a",
            base_thread_id="thread-a",
            candidate_run_id="run-b",
            candidate_thread_id="thread-b",
        ),
    )

    assert result["duration_delta_ms"] == -300
    assert result["token_delta"] == -50
    assert result["base_primary_cause"] == "NONE"


@pytest.mark.parametrize("limit", [0, 101])
def test_list_runs_rejects_unbounded_windows(limit: int) -> None:
    tools = FlowLensInspectorTools(FakeGatewayClient([]))

    with pytest.raises(ValueError, match="limit"):
        asyncio.run(tools.list_runs(limit=limit))


def test_server_requires_a_platform_token_verifier() -> None:
    verifier = PlatformTokenVerifier()
    auth = AuthSettings(
        issuer_url="http://gateway:8000",
        resource_server_url="http://flowlens-inspector:8012",
        required_scopes=["agentops.runs.read"],
    )

    from flowlens_inspector_mcp.server import create_server

    server = create_server(
        FakeGatewayClient([]),
        host="0.0.0.0",
        port=8012,
        token_verifier=verifier,
        auth=auth,
    )

    assert server._token_verifier is verifier
    assert server.settings.auth.required_scopes == ["agentops.runs.read"]


def test_read_tools_require_delegated_read_scope(monkeypatch) -> None:
    monkeypatch.setattr("flowlens_inspector_mcp.server.get_access_token", lambda: None)

    with pytest.raises(PermissionError, match="agentops.runs.read"):
        require_scope("agentops.runs.read")
