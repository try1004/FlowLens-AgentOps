"""Environment-backed settings for SQLite Analytics MCP."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class SQLiteAnalyticsSettings:
    database_path: Path
    host: str
    port: int
    issuer_url: str
    resource_url: str

    @classmethod
    def from_env(cls) -> SQLiteAnalyticsSettings:
        return cls(
            database_path=Path(
                os.getenv(
                    "SQLITE_ANALYTICS_DATABASE_PATH",
                    "/var/lib/sqlite-analytics/analytics.db",
                ),
            ),
            host=os.getenv("SQLITE_ANALYTICS_HOST", "0.0.0.0"),
            port=int(os.getenv("SQLITE_ANALYTICS_PORT", "8011")),
            issuer_url=os.getenv(
                "SQLITE_ANALYTICS_ISSUER_URL",
                "http://gateway:8000",
            ).rstrip("/"),
            resource_url=os.getenv(
                "SQLITE_ANALYTICS_RESOURCE_URL",
                "http://sqlite-analytics:8011",
            ).rstrip("/"),
        )
