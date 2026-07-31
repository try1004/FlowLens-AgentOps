"""Streamable HTTP MCP server for FlowLens read-only investigation tools."""

from __future__ import annotations

from typing import Any, Protocol

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP

from flowlens_inspector_mcp.auth import PlatformTokenVerifier
from flowlens_inspector_mcp.gateway_client import GatewayClient
from flowlens_inspector_mcp.settings import InspectorSettings


class InspectorGateway(Protocol):
    async def health_check(self) -> dict[str, Any]: ...

    async def list_runs(self, **params: Any) -> dict[str, Any]: ...

    async def get_diagnostics(self, thread_id: str, run_id: str) -> dict[str, Any]: ...

    async def get_timeline(self, thread_id: str, run_id: str, **params: Any) -> dict[str, Any]: ...


def require_scope(scope: str) -> None:
    """Require a delegated caller scope after MCP tool discovery succeeds."""

    access_token = get_access_token()
    if access_token is None or scope not in access_token.scopes:
        raise PermissionError(f"MCP tool requires delegated scope: {scope}")


class FlowLensInspectorTools:
    """Transport-independent handlers for the five read-only tools."""

    def __init__(self, gateway: InspectorGateway) -> None:
        self._gateway = gateway

    @staticmethod
    def _bounded_limit(limit: int) -> int:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        return limit

    async def health_check(self) -> dict[str, Any]:
        """Return MCP's dependency health without exposing configuration."""

        return {"schema_version": 1, **await self._gateway.health_check()}

    async def list_runs(self, limit: int = 20, thread_id: str | None = None) -> dict[str, Any]:
        """List only runs Gateway authorizes for the bearer identity."""

        return {
            "schema_version": 1,
            **await self._gateway.list_runs(
                limit=self._bounded_limit(limit),
                thread_id=thread_id,
            ),
        }

    async def get_run_diagnostics(self, thread_id: str, run_id: str) -> dict[str, Any]:
        """Return deterministic diagnostics for one authorized run."""

        return {"schema_version": 1, **await self._gateway.get_diagnostics(thread_id, run_id)}

    async def get_timeline_window(
        self,
        thread_id: str,
        run_id: str,
        limit: int = 20,
        after_seq: int | None = None,
    ) -> dict[str, Any]:
        """Return a bounded normalized Timeline window for one run."""

        return {
            "schema_version": 1,
            **await self._gateway.get_timeline(
                thread_id,
                run_id,
                limit=self._bounded_limit(limit),
                after_seq=after_seq,
            ),
        }

    async def compare_runs(
        self,
        base_run_id: str,
        base_thread_id: str,
        candidate_run_id: str,
        candidate_thread_id: str,
    ) -> dict[str, Any]:
        """Compare two Gateway-authorized diagnostics without invoking an LLM."""

        base, candidate = await self._gateway.get_diagnostics(base_thread_id, base_run_id), await self._gateway.get_diagnostics(candidate_thread_id, candidate_run_id)
        base_metrics = base.get("metrics", {})
        candidate_metrics = candidate.get("metrics", {})
        return {
            "schema_version": 1,
            "base_run_id": base_run_id,
            "candidate_run_id": candidate_run_id,
            "duration_delta_ms": int(candidate_metrics.get("duration_ms", 0)) - int(base_metrics.get("duration_ms", 0)),
            "token_delta": int(candidate_metrics.get("total_tokens", 0)) - int(base_metrics.get("total_tokens", 0)),
            "base_primary_cause": base.get("failure_attribution", {}).get("primary_cause", "UNKNOWN"),
            "candidate_primary_cause": candidate.get("failure_attribution", {}).get("primary_cause", "UNKNOWN"),
        }


def create_server(
    gateway: InspectorGateway,
    *,
    host: str,
    port: int,
    token_verifier: TokenVerifier | None = None,
    auth: AuthSettings | None = None,
) -> FastMCP:
    """Register Inspector handlers on a Streamable HTTP FastMCP server."""

    if (token_verifier is None) != (auth is None):
        raise ValueError("token_verifier and auth must be configured together")

    handlers = FlowLensInspectorTools(gateway)
    server = FastMCP(
        "FlowLens Inspector MCP",
        instructions="Use these read-only tools to inspect authorized FlowLens AgentOps runs.",
        host=host,
        port=port,
        streamable_http_path="/mcp",
        token_verifier=token_verifier,
        auth=auth,
    )

    async def health_check() -> dict[str, Any]:
        require_scope("agentops.health.read")
        return await handlers.health_check()

    async def list_runs(
        limit: int = 20,
        thread_id: str | None = None,
    ) -> dict[str, Any]:
        require_scope("agentops.runs.read")
        return await handlers.list_runs(limit=limit, thread_id=thread_id)

    async def get_run_diagnostics(thread_id: str, run_id: str) -> dict[str, Any]:
        require_scope("agentops.diagnostics.read")
        return await handlers.get_run_diagnostics(thread_id, run_id)

    async def get_timeline_window(
        thread_id: str,
        run_id: str,
        limit: int = 20,
        after_seq: int | None = None,
    ) -> dict[str, Any]:
        require_scope("agentops.timeline.read")
        return await handlers.get_timeline_window(
            thread_id,
            run_id,
            limit=limit,
            after_seq=after_seq,
        )

    async def compare_runs(
        base_run_id: str,
        base_thread_id: str,
        candidate_run_id: str,
        candidate_thread_id: str,
    ) -> dict[str, Any]:
        require_scope("agentops.runs.compare")
        return await handlers.compare_runs(
            base_run_id,
            base_thread_id,
            candidate_run_id,
            candidate_thread_id,
        )

    server.tool()(health_check)
    server.tool()(list_runs)
    server.tool()(get_run_diagnostics)
    server.tool()(get_timeline_window)
    server.tool()(compare_runs)
    return server


def main() -> None:
    """Start the authenticated Streamable HTTP Inspector MCP service."""

    settings = InspectorSettings.from_env()
    server = create_server(
        GatewayClient(settings.gateway_url),
        host=settings.host,
        port=settings.port,
        token_verifier=PlatformTokenVerifier(),
        auth=AuthSettings(
            issuer_url=settings.issuer_url,
            resource_server_url=settings.resource_url,
            required_scopes=[],
        ),
    )
    server.run(transport="streamable-http")
