"""Read-only SQL policy tests for SQLite Analytics MCP."""

from __future__ import annotations

import pytest
from sqlite_analytics_mcp.query_guard import ReadonlyQueryError, validate_readonly_sql


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT category, COUNT(*) FROM incidents GROUP BY category",
        "WITH recent AS (SELECT * FROM incidents) SELECT * FROM recent",
        "EXPLAIN QUERY PLAN SELECT * FROM incidents",
    ],
)
def test_allows_readonly_query_forms(statement: str) -> None:
    assert validate_readonly_sql(statement) == statement


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO incidents VALUES (1, 'bad')",
        "UPDATE incidents SET severity = 'high'",
        "DELETE FROM incidents",
        "CREATE TABLE hidden (id INTEGER)",
        "ATTACH DATABASE 'other.db' AS other",
        "PRAGMA writable_schema = 1",
    ],
)
def test_rejects_mutating_or_escape_sql(statement: str) -> None:
    with pytest.raises(ReadonlyQueryError):
        validate_readonly_sql(statement)
