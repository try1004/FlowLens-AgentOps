"""Integration test for the idempotent FlowLens tenant migration."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def _load_migration():
    migration_path = (
        Path(__file__).parents[1]
        / "packages"
        / "harness"
        / "deerflow"
        / "persistence"
        / "migrations"
        / "versions"
        / "20260728_0001_flowlens_mcp_tenant.py"
    )
    spec = importlib.util.spec_from_file_location(
        "flowlens_tenant_migration",
        migration_path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_tenant_migration_upgrades_legacy_schema_idempotently(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    metadata = sa.MetaData()
    sa.Table(
        "users",
        metadata,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
    )
    sa.Table(
        "runs",
        metadata,
        sa.Column("run_id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    metadata.create_all(engine)

    migration = _load_migration()
    with engine.begin() as connection:
        operations = Operations(MigrationContext.configure(connection))
        migration.op = operations
        migration.upgrade()
        migration.upgrade()

        inspector = sa.inspect(connection)
        user_columns = {
            column["name"]: column
            for column in inspector.get_columns("users")
        }
        run_columns = {
            column["name"]: column
            for column in inspector.get_columns("runs")
        }
        run_indexes = {
            index["name"]
            for index in inspector.get_indexes("runs")
        }

    assert user_columns["tenant_id"]["nullable"] is False
    assert run_columns["tenant_id"]["nullable"] is False
    assert "ix_runs_tenant_user_created" in run_indexes
