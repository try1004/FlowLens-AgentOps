"""Bounded HTTP client for Gateway-owned AgentOps data."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
from mcp.server.auth.middleware.auth_context import get_access_token


class GatewayClient:
    """Call only existing read-only Gateway endpoints with one bearer token."""

    def __init__(
        self,
        base_url: str,
        *,
        token_provider: Callable[[], str] | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token_provider = token_provider

    @property
    def request_headers(self) -> dict[str, str]:
        """Return a caller-bound header for the current tool invocation."""

        if self._token_provider is not None:
            token = self._token_provider()
        else:
            access_token = get_access_token()
            if access_token is None:
                raise RuntimeError("Inspector MCP request is not authenticated")
            token = access_token.token
        return {"Authorization": f"Bearer {token}"}

    async def health_check(self) -> dict[str, Any]:
        return await self._get("/health")

    async def list_runs(self, **params: Any) -> dict[str, Any]:
        return await self._get("/api/agentops/runs", params=params)

    async def get_diagnostics(self, thread_id: str, run_id: str) -> dict[str, Any]:
        return await self._get(
            f"/api/threads/{thread_id}/runs/{run_id}/diagnostics",
        )

    async def get_timeline(self, thread_id: str, run_id: str, **params: Any) -> dict[str, Any]:
        return await self._get(
            f"/api/threads/{thread_id}/runs/{run_id}/timeline",
            params=params,
        )

    async def _get(self, path: str, *, params: dict[str, Any] | None = None) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                f"{self._base_url}{path}",
                headers=self.request_headers,
                params=params,
            )
        response.raise_for_status()
        payload = response.json()
        return payload if isinstance(payload, dict) else {"items": payload}
