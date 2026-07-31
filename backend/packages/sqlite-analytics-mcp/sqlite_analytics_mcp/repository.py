"""Bounded, read-only SQLite access for analytics MCP tools."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .query_guard import validate_readonly_sql


@dataclass(frozen=True, slots=True)
class QueryResult:
    """Serializable result returned by a bounded analytics query."""

    columns: list[str]
    rows: list[list[object]]
    truncated: bool


class SQLiteAnalyticsRepository:
    """Owns database initialization and per-request read-only connections."""

    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path

    def initialize(self) -> None:
        """Create the deterministic local demonstration schema once."""

        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._database_path) as connection:
            connection.executescript(
                (Path(__file__).parent / "seed.sql").read_text(
                    encoding="utf-8",
                ),
            )

    def execute_readonly(self, statement: str, *, limit: int) -> QueryResult:
        """Execute a permitted query and return at most ``limit`` rows."""

        if limit < 1 or limit > 100:
            raise ValueError("limit must be between 1 and 100")
        query = validate_readonly_sql(statement)
        with self._connect() as connection:
            cursor = connection.execute(query)
            columns = [column[0] for column in cursor.description or []]
            fetched = cursor.fetchmany(limit + 1)
        return QueryResult(
            columns=columns,
            rows=[list(row) for row in fetched[:limit]],
            truncated=len(fetched) > limit,
        )

    def execute_raw_for_defense_test(self, statement: str) -> None:
        """Exercise SQLite authorization without bypassing connection policy."""

        with self._connect() as connection:
            connection.execute(statement)

    def schema_overview(self) -> list[dict[str, str]]:
        """Return permitted tables and their SQLite-defined columns."""

        with self._connect() as connection:
            tables = connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name",
            ).fetchall()
        return [{"name": str(row[0])} for row in tables]

    def describe_table(self, table_name: str) -> list[dict[str, str]]:
        """Return column names and declared types for an allowed table."""

        if table_name not in {"agent_runs", "tool_calls"}:
            raise ValueError("Unknown analytics table")
        with self._connect() as connection:
            rows = connection.execute(
                f"PRAGMA table_info({table_name})",
            ).fetchall()
        return [{"name": str(row[1]), "type": str(row[2])} for row in rows]

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path)
        connection.set_authorizer(_readonly_authorizer)
        return connection


def _readonly_authorizer(
    action_code: int,
    parameter_one: str | None,
    parameter_two: str | None,
    database_name: str | None,
    trigger_name: str | None,
) -> int:
    """Deny mutations and escape hatches at the SQLite virtual machine layer."""

    del parameter_one, database_name, trigger_name
    denied_actions = {
        sqlite3.SQLITE_ALTER_TABLE,
        sqlite3.SQLITE_ANALYZE,
        sqlite3.SQLITE_ATTACH,
        sqlite3.SQLITE_CREATE_INDEX,
        sqlite3.SQLITE_CREATE_TABLE,
        sqlite3.SQLITE_CREATE_TEMP_INDEX,
        sqlite3.SQLITE_CREATE_TEMP_TABLE,
        sqlite3.SQLITE_CREATE_TEMP_TRIGGER,
        sqlite3.SQLITE_CREATE_TEMP_VIEW,
        sqlite3.SQLITE_CREATE_TRIGGER,
        sqlite3.SQLITE_CREATE_VIEW,
        sqlite3.SQLITE_DELETE,
        sqlite3.SQLITE_DETACH,
        sqlite3.SQLITE_DROP_INDEX,
        sqlite3.SQLITE_DROP_TABLE,
        sqlite3.SQLITE_DROP_TEMP_INDEX,
        sqlite3.SQLITE_DROP_TEMP_TABLE,
        sqlite3.SQLITE_DROP_TEMP_TRIGGER,
        sqlite3.SQLITE_DROP_TEMP_VIEW,
        sqlite3.SQLITE_DROP_TRIGGER,
        sqlite3.SQLITE_DROP_VIEW,
        sqlite3.SQLITE_INSERT,
        sqlite3.SQLITE_PRAGMA,
        sqlite3.SQLITE_REINDEX,
        sqlite3.SQLITE_TRANSACTION,
        sqlite3.SQLITE_UPDATE,
    }
    if action_code in denied_actions:
        return sqlite3.SQLITE_DENY
    if action_code == sqlite3.SQLITE_FUNCTION and parameter_two == "load_extension":
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK
