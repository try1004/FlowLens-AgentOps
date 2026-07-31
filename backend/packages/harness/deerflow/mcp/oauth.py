"""OAuth token support for MCP HTTP/SSE servers."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from deerflow.config.extensions_config import ExtensionsConfig, McpOAuthConfig
from deerflow.runtime.diagnostics.emitter import DiagnosticRecorder, find_diagnostic_recorder

logger = logging.getLogger(__name__)
RUNTIME_DELEGATION_GRANT = "urn:deerflow:params:oauth:grant-type:runtime-delegation"


def _record_oauth_event(
    recorder: DiagnosticRecorder | None,
    event_type: str,
    *,
    server_name: str,
    grant_type: str,
    status: str,
    span_id: str,
    duration_ms: int | None = None,
    error_type: str | None = None,
) -> None:
    if recorder is None:
        return
    metadata = {
        "server_name": server_name,
        "grant_type": grant_type,
    }
    if error_type is not None:
        metadata["error_type"] = error_type
    try:
        recorder.record_diagnostic_event(
            event_type,
            component=server_name,
            status=status,
            span_id=span_id,
            duration_ms=duration_ms,
            metadata=metadata,
        )
    except Exception:
        logger.warning("Failed to record MCP OAuth diagnostic event", exc_info=True)


@dataclass
class _OAuthToken:
    """Cached OAuth token."""

    access_token: str
    token_type: str
    expires_at: datetime


class OAuthTokenManager:
    """Acquire/cache/refresh OAuth tokens for MCP servers."""

    def __init__(self, oauth_by_server: dict[str, McpOAuthConfig]):
        self._oauth_by_server = oauth_by_server
        self._tokens: dict[str, _OAuthToken] = {}
        self._locks: dict[str, asyncio.Lock] = {name: asyncio.Lock() for name in oauth_by_server}

    @classmethod
    def from_extensions_config(cls, extensions_config: ExtensionsConfig) -> OAuthTokenManager:
        oauth_by_server: dict[str, McpOAuthConfig] = {}
        for server_name, server_config in extensions_config.get_enabled_mcp_servers().items():
            if server_config.oauth and server_config.oauth.enabled:
                oauth_by_server[server_name] = server_config.oauth
        return cls(oauth_by_server)

    def has_oauth_servers(self) -> bool:
        return bool(self._oauth_by_server)

    def oauth_server_names(self) -> list[str]:
        return list(self._oauth_by_server.keys())

    async def get_authorization_header(
        self,
        server_name: str,
        *,
        recorder: DiagnosticRecorder | None = None,
        runtime: Any | None = None,
        for_discovery: bool = False,
    ) -> str | None:
        oauth = self._oauth_by_server.get(server_name)
        if not oauth:
            return None

        grant_type = oauth.discovery_grant_type if for_discovery and oauth.discovery_grant_type else oauth.grant_type
        if grant_type == RUNTIME_DELEGATION_GRANT:
            fresh = await self._fetch_token(
                server_name,
                oauth,
                grant_type=grant_type,
                runtime=runtime,
                recorder=recorder,
            )
            return f"{fresh.token_type} {fresh.access_token}"

        token = self._tokens.get(server_name)
        if token and not self._is_expiring(token, oauth):
            return f"{token.token_type} {token.access_token}"

        lock = self._locks[server_name]
        async with lock:
            token = self._tokens.get(server_name)
            if token and not self._is_expiring(token, oauth):
                return f"{token.token_type} {token.access_token}"

            fresh = await self._fetch_token(
                server_name,
                oauth,
                grant_type=grant_type,
                recorder=recorder,
            )
            self._tokens[server_name] = fresh
            logger.info(f"Refreshed OAuth access token for MCP server: {server_name}")
            return f"{fresh.token_type} {fresh.access_token}"

    @staticmethod
    def _is_expiring(token: _OAuthToken, oauth: McpOAuthConfig) -> bool:
        now = datetime.now(UTC)
        return token.expires_at <= now + timedelta(seconds=max(oauth.refresh_skew_seconds, 0))

    async def _fetch_token(
        self,
        server_name: str,
        oauth: McpOAuthConfig,
        *,
        grant_type: str,
        runtime: Any | None = None,
        recorder: DiagnosticRecorder | None = None,
    ) -> _OAuthToken:
        started_at = time.monotonic()
        span_id = f"mcp-oauth:{server_name}:{time.time_ns()}"
        _record_oauth_event(
            recorder,
            "mcp.oauth.refresh",
            server_name=server_name,
            grant_type=grant_type,
            status="running",
            span_id=span_id,
        )
        try:
            token = await self._fetch_token_unobserved(
                oauth,
                grant_type=grant_type,
                runtime=runtime,
            )
        except Exception as exc:
            _record_oauth_event(
                recorder,
                "mcp.oauth.error",
                server_name=server_name,
                grant_type=grant_type,
                status="error",
                span_id=span_id,
                duration_ms=int((time.monotonic() - started_at) * 1000),
                error_type=type(exc).__name__,
            )
            raise
        _record_oauth_event(
            recorder,
            "mcp.oauth.refresh",
            server_name=server_name,
            grant_type=grant_type,
            status="success",
            span_id=span_id,
            duration_ms=int((time.monotonic() - started_at) * 1000),
        )
        return token

    async def _fetch_token_unobserved(
        self,
        oauth: McpOAuthConfig,
        *,
        grant_type: str,
        runtime: Any | None = None,
    ) -> _OAuthToken:
        import httpx  # pyright: ignore[reportMissingImports]

        data: dict[str, str] = {
            "grant_type": grant_type,
            **oauth.extra_token_params,
        }

        if oauth.scope:
            data["scope"] = oauth.scope
        if oauth.audience:
            data["audience"] = oauth.audience

        if grant_type == "client_credentials":
            if not oauth.client_id or not oauth.client_secret:
                raise ValueError("OAuth client_credentials requires client_id and client_secret")
            data["client_id"] = oauth.client_id
            data["client_secret"] = oauth.client_secret
        elif grant_type == "refresh_token":
            if not oauth.refresh_token:
                raise ValueError("OAuth refresh_token grant requires refresh_token")
            data["refresh_token"] = oauth.refresh_token
            if oauth.client_id:
                data["client_id"] = oauth.client_id
            if oauth.client_secret:
                data["client_secret"] = oauth.client_secret
        elif grant_type == RUNTIME_DELEGATION_GRANT:
            if not oauth.client_id or not oauth.client_secret:
                raise ValueError("Runtime delegation requires client_id and client_secret")
            context = getattr(runtime, "context", None)
            if not isinstance(context, dict):
                raise ValueError("Runtime delegation requires an MCP tool runtime")
            user_id = context.get("user_id")
            run_id = context.get("run_id")
            if not user_id or not run_id:
                raise ValueError("Runtime delegation requires user_id and run_id")
            data.update(
                {
                    "client_id": oauth.client_id,
                    "client_secret": oauth.client_secret,
                    "subject_user_id": str(user_id),
                    "origin_run_id": str(run_id),
                }
            )
        else:
            raise ValueError(f"Unsupported OAuth grant type: {grant_type}")

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(oauth.token_url, data=data)
            response.raise_for_status()
            payload = response.json()

        access_token = payload.get(oauth.token_field)
        if not access_token:
            raise ValueError(f"OAuth token response missing '{oauth.token_field}'")

        token_type = str(payload.get(oauth.token_type_field, oauth.default_token_type) or oauth.default_token_type)

        expires_in_raw = payload.get(oauth.expires_in_field, 3600)
        try:
            expires_in = int(expires_in_raw)
        except (TypeError, ValueError):
            expires_in = 3600

        expires_at = datetime.now(UTC) + timedelta(seconds=max(expires_in, 1))
        return _OAuthToken(access_token=access_token, token_type=token_type, expires_at=expires_at)


def build_oauth_tool_interceptor(extensions_config: ExtensionsConfig) -> Any | None:
    """Build a tool interceptor that injects OAuth Authorization headers."""
    token_manager = OAuthTokenManager.from_extensions_config(extensions_config)
    if not token_manager.has_oauth_servers():
        return None

    async def oauth_interceptor(request: Any, handler: Any) -> Any:
        recorder = find_diagnostic_recorder(getattr(request, "runtime", None))
        header = await token_manager.get_authorization_header(
            request.server_name,
            recorder=recorder,
            runtime=getattr(request, "runtime", None),
        )
        if not header:
            return await handler(request)

        updated_headers = dict(request.headers or {})
        updated_headers["Authorization"] = header
        return await handler(request.override(headers=updated_headers))

    return oauth_interceptor


async def get_initial_oauth_headers(extensions_config: ExtensionsConfig) -> dict[str, str]:
    """Get initial OAuth Authorization headers for MCP server connections."""
    token_manager = OAuthTokenManager.from_extensions_config(extensions_config)
    if not token_manager.has_oauth_servers():
        return {}

    headers: dict[str, str] = {}
    for server_name in token_manager.oauth_server_names():
        headers[server_name] = (
            await token_manager.get_authorization_header(
                server_name,
                for_discovery=True,
            )
            or ""
        )

    return {name: value for name, value in headers.items() if value}
