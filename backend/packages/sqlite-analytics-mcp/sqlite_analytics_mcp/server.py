"""Streamable HTTP MCP server for bounded SQLite analytics."""

from __future__ import annotations

from typing import Any

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP

from app.gateway.auth.platform_tokens import (
    PlatformTokenError,
    PlatformTokenSettings,
    verify_platform_token,
)

from .repository import SQLiteAnalyticsRepository
from .settings import SQLiteAnalyticsSettings


class PlatformTokenVerifier:
    """Adapt signed DeerFlow platform tokens to FastMCP authentication."""

    def __init__(self, settings: PlatformTokenSettings | None = None) -> None:
        self._settings = settings

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            claims = verify_platform_token(token, self._settings)
        except PlatformTokenError:
            return None
        return AccessToken(
            token=token,
            client_id=claims.azp,
            scopes=claims.scope,
            expires_at=int(claims.exp.timestamp()),
        )


def require_scope(scope: str) -> None:
    """Require an analytics scope after unauthenticated discovery is complete."""

    access_token = get_access_token()
    if access_token is None or scope not in access_token.scopes:
        raise PermissionError(f"MCP tool requires delegated scope: {scope}")


class SQLiteAnalyticsTools:
    """Tool handlers with no dependency on MCP transport internals."""

    def __init__(self, repository: SQLiteAnalyticsRepository) -> None:
        self._repository = repository

    def schema_overview(self) -> dict[str, Any]:
        """List the read-only local demonstration tables."""

        return {
            "schema_version": 1,
            "tables": self._repository.schema_overview(),
        }

    def describe_table(self, table_name: str) -> dict[str, Any]:
        """Describe one documented demonstration table."""

        return {
            "schema_version": 1,
            "table": table_name,
            "columns": self._repository.describe_table(table_name),
        }

    def query_readonly(self, statement: str, limit: int = 50) -> dict[str, Any]:
        """Run a bounded SQL query accepted by the read-only policy."""

        result = self._repository.execute_readonly(statement, limit=limit)
        return {
            "schema_version": 1,
            "columns": result.columns,
            "rows": result.rows,
            "row_count": len(result.rows),
            "truncated": result.truncated,
        }


def create_server(
    repository: SQLiteAnalyticsRepository,
    *,
    host: str,
    port: int,
    token_verifier: TokenVerifier | None = None,
    auth: AuthSettings | None = None,
) -> FastMCP:
    """Create an MCP application that exposes the three analytics tools."""

    if (token_verifier is None) != (auth is None):
        raise ValueError("token_verifier and auth must be configured together")

    handlers = SQLiteAnalyticsTools(repository)
    server = FastMCP(
        "SQLite Analytics MCP",
        instructions=("Use schema_overview and describe_table before query_readonly. All database access is read-only and bounded."),
        host=host,
        port=port,
        streamable_http_path="/mcp",
        token_verifier=token_verifier,
        auth=auth,
    )

    def schema_overview() -> dict[str, Any]:
        """List the allowed local demonstration tables before any SQL query.

        Use this first to discover the read-only analytics schema. The result is
        local demonstration data and never represents production telemetry.
        """
        require_scope("analytics.schema.read")
        return handlers.schema_overview()

    def describe_table(table_name: str) -> dict[str, Any]:
        """Describe columns for one allowed local demonstration table.

        Call this after schema_overview and before querying a table for the
        first time. Supported tables are agent_runs and tool_calls.
        """
        require_scope("analytics.schema.read")
        return handlers.describe_table(table_name)

    def query_readonly(statement: str, limit: int = 50) -> dict[str, Any]:
        """Run one bounded read-only SQL statement against local demo analytics.

        Only SELECT, WITH, and EXPLAIN QUERY PLAN statements are accepted. Do
        not use writes, DDL, PRAGMA, ATTACH, or multiple statements.
        """
        require_scope("analytics.query.read")
        return handlers.query_readonly(statement, limit=limit)

    server.tool()(schema_overview)
    server.tool()(describe_table)
    server.tool()(query_readonly)
    return server


def main() -> None:
    """Initialize local data and serve MCP over Streamable HTTP."""

    settings = SQLiteAnalyticsSettings.from_env()
    repository = SQLiteAnalyticsRepository(settings.database_path)
    repository.initialize()
    server = create_server(
        repository,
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


if __name__ == "__main__":
    main()
