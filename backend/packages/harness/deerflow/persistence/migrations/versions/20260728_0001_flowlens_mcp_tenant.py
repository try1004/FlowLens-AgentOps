"""Add tenant ownership to users and runs.

Revision ID: 20260728_0001
Revises:
Create Date: 2026-07-28
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "20260728_0001"
down_revision = None
branch_labels = None
depends_on = None

_DEFAULT_TENANT_ID = "default"
_INDEX_NAME = "ix_runs_tenant_user_created"


def _columns(table_name: str) -> dict[str, Mapping[str, Any]]:
    inspector = sa.inspect(op.get_bind())
    return {
        column["name"]: column
        for column in inspector.get_columns(table_name)
    }


def _index_names(table_name: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {
        index["name"]
        for index in inspector.get_indexes(table_name)
        if index.get("name")
    }


def _ensure_tenant_column(table_name: str) -> None:
    columns = _columns(table_name)
    if "tenant_id" not in columns:
        op.add_column(
            table_name,
            sa.Column(
                "tenant_id",
                sa.String(length=64),
                nullable=False,
                server_default=sa.text(f"'{_DEFAULT_TENANT_ID}'"),
            ),
        )
        return

    op.execute(
        sa.text(
            f"UPDATE {table_name} "
            "SET tenant_id = :tenant_id "
            "WHERE tenant_id IS NULL OR tenant_id = ''"
        ).bindparams(tenant_id=_DEFAULT_TENANT_ID)
    )
    if columns["tenant_id"].get("nullable", True):
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.alter_column(
                "tenant_id",
                existing_type=sa.String(length=64),
                nullable=False,
                server_default=sa.text(f"'{_DEFAULT_TENANT_ID}'"),
            )


def upgrade() -> None:
    _ensure_tenant_column("users")
    _ensure_tenant_column("runs")

    if _INDEX_NAME not in _index_names("runs"):
        op.create_index(
            _INDEX_NAME,
            "runs",
            ["tenant_id", "user_id", "created_at"],
            unique=False,
        )


def downgrade() -> None:
    if _INDEX_NAME in _index_names("runs"):
        op.drop_index(_INDEX_NAME, table_name="runs")

    for table_name in ("runs", "users"):
        if "tenant_id" in _columns(table_name):
            with op.batch_alter_table(table_name) as batch_op:
                batch_op.drop_column("tenant_id")
