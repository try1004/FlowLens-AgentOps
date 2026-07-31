"""SQLite execution boundary tests for SQLite Analytics MCP."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlite_analytics_mcp.repository import SQLiteAnalyticsRepository


@pytest.fixture()
def repository(tmp_path: Path) -> SQLiteAnalyticsRepository:
    database_path = tmp_path / "analytics.db"
    repository = SQLiteAnalyticsRepository(database_path)
    repository.initialize()
    return repository


def test_executes_readonly_query_with_bounded_rows(repository: SQLiteAnalyticsRepository) -> None:
    result = repository.execute_readonly(
        "SELECT run_id, status FROM agent_runs ORDER BY run_id",
        limit=1,
    )

    assert result.columns == ["run_id", "status"]
    assert len(result.rows) == 1
    assert result.truncated is True


def test_sqlite_authorizer_rejects_write_even_when_called_directly(
    repository: SQLiteAnalyticsRepository,
) -> None:
    with pytest.raises(sqlite3.DatabaseError, match="not authorized"):
        repository.execute_raw_for_defense_test(
            "DELETE FROM agent_runs",
        )
