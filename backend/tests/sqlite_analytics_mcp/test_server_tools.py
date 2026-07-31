"""Public tool contract tests for SQLite Analytics MCP."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from mcp.server.auth.settings import AuthSettings
from sqlite_analytics_mcp.repository import SQLiteAnalyticsRepository
from sqlite_analytics_mcp.server import (
    PlatformTokenVerifier,
    SQLiteAnalyticsTools,
    create_server,
    require_scope,
)


@pytest.fixture()
def tools(tmp_path: Path) -> SQLiteAnalyticsTools:
    repository = SQLiteAnalyticsRepository(tmp_path / "analytics.db")
    repository.initialize()
    return SQLiteAnalyticsTools(repository)


def test_schema_overview_exposes_only_documented_tables(
    tools: SQLiteAnalyticsTools,
) -> None:
    result = tools.schema_overview()

    assert result["schema_version"] == 1
    assert [table["name"] for table in result["tables"]] == [
        "agent_runs",
        "tool_calls",
    ]


def test_query_readonly_returns_bounded_structured_rows(
    tools: SQLiteAnalyticsTools,
) -> None:
    result = tools.query_readonly(
        "SELECT status, COUNT(*) AS run_count FROM agent_runs GROUP BY status",
        limit=10,
    )

    assert result["columns"] == ["status", "run_count"]
    assert result["row_count"] == 2
    assert result["truncated"] is False


def test_describe_table_rejects_unknown_table(tools: SQLiteAnalyticsTools) -> None:
    with pytest.raises(ValueError, match="Unknown analytics table"):
        tools.describe_table("sqlite_master")


def test_server_registers_tools_on_the_configured_http_endpoint(
    tmp_path: Path,
) -> None:
    repository = SQLiteAnalyticsRepository(tmp_path / "analytics.db")
    repository.initialize()

    server = create_server(repository, host="127.0.0.1", port=8013)

    registered_tools = asyncio.run(server.list_tools())
    assert {tool.name for tool in registered_tools} == {
        "schema_overview",
        "describe_table",
        "query_readonly",
    }
    assert all(tool.description for tool in registered_tools)
    assert server.settings.host == "127.0.0.1"
    assert server.settings.port == 8013


def test_server_can_require_platform_token_authentication(tmp_path: Path) -> None:
    repository = SQLiteAnalyticsRepository(tmp_path / "analytics.db")
    repository.initialize()
    verifier = PlatformTokenVerifier()
    auth = AuthSettings(
        issuer_url="http://gateway:8000",
        resource_server_url="http://sqlite-analytics:8011",
        required_scopes=[],
    )

    server = create_server(
        repository,
        host="127.0.0.1",
        port=8013,
        token_verifier=verifier,
        auth=auth,
    )

    assert server._token_verifier is verifier


def test_sql_tools_require_a_delegated_query_scope(monkeypatch) -> None:
    monkeypatch.setattr("sqlite_analytics_mcp.server.get_access_token", lambda: None)

    with pytest.raises(PermissionError, match="analytics.query.read"):
        require_scope("analytics.query.read")
