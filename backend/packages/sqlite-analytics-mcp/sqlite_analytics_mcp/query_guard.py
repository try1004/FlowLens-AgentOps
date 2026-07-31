"""Conservative SQL allowlist for the SQLite Analytics MCP service."""

from __future__ import annotations

import re


class ReadonlyQueryError(ValueError):
    """Raised when a query is outside the read-only analytics contract."""


_MUTATING_OR_ESCAPE_KEYWORDS = re.compile(
    r"\b("
    r"alter|analyze|attach|begin|commit|create|delete|detach|drop|"
    r"insert|pragma|reindex|release|replace|rollback|savepoint|update|vacuum"
    r")\b",
    re.IGNORECASE,
)
_READONLY_PREFIX = re.compile(r"^(select|with\b|explain\s+query\s+plan\s+(select|with\b))", re.IGNORECASE)


def validate_readonly_sql(statement: str) -> str:
    """Return a single permitted query or reject it before SQLite sees it."""

    normalized = statement.strip()
    if not normalized:
        raise ReadonlyQueryError("A SQL statement is required")
    if normalized.endswith(";"):
        normalized = normalized[:-1].rstrip()
    if ";" in normalized:
        raise ReadonlyQueryError("Multiple SQL statements are not allowed")
    if not _READONLY_PREFIX.match(normalized):
        raise ReadonlyQueryError("Only SELECT, WITH ... SELECT, and EXPLAIN QUERY PLAN are allowed")
    if _MUTATING_OR_ESCAPE_KEYWORDS.search(normalized):
        raise ReadonlyQueryError("The SQLite Analytics MCP only permits read-only queries")
    return normalized
