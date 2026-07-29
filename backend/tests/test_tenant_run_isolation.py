"""Tenant-aware ownership tests for users, runtime context, and runs."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.gateway.auth.models import User
from app.gateway.services import inject_authenticated_user_context
from deerflow.persistence.run import RunRepository
from deerflow.runtime import RunManager
from deerflow.runtime.runs.store.memory import MemoryRunStore
from deerflow.runtime.user_context import reset_current_user, set_current_user


async def _make_repo(tmp_path) -> RunRepository:
    from deerflow.persistence.engine import get_session_factory, init_engine

    url = f"sqlite+aiosqlite:///{tmp_path / 'tenant-runs.db'}"
    await init_engine("sqlite", url=url, sqlite_dir=str(tmp_path))
    return RunRepository(get_session_factory())


async def _cleanup_repo() -> None:
    from deerflow.persistence.engine import close_engine

    await close_engine()


@pytest.mark.anyio
async def test_run_repository_requires_matching_tenant_and_user(tmp_path):
    repo = await _make_repo(tmp_path)
    try:
        await repo.put(
            "run-a",
            thread_id="thread-a",
            user_id="user-a",
            tenant_id="tenant-a",
        )

        assert await repo.get("run-a", user_id="user-a", tenant_id="tenant-a") is not None
        assert await repo.get("run-a", user_id="user-a", tenant_id="tenant-b") is None
        assert await repo.get("run-a", user_id="user-b", tenant_id="tenant-a") is None
    finally:
        await _cleanup_repo()


@pytest.mark.anyio
async def test_memory_store_applies_the_same_tenant_and_user_filter():
    store = MemoryRunStore()
    await store.put(
        "run-a",
        thread_id="thread-a",
        user_id="user-a",
        tenant_id="tenant-a",
    )

    assert await store.get("run-a", user_id="user-a", tenant_id="tenant-a") is not None
    assert await store.get("run-a", user_id="user-a", tenant_id="tenant-b") is None
    assert await store.get("run-a", user_id="user-b", tenant_id="tenant-a") is None


@pytest.mark.anyio
async def test_run_manager_captures_immutable_owner_and_filters_memory():
    manager = RunManager(store=MemoryRunStore())
    token = set_current_user(
        SimpleNamespace(id="user-a", tenant_id="tenant-a"),
    )
    try:
        record = await manager.create("thread-a")
    finally:
        reset_current_user(token)

    assert record.user_id == "user-a"
    assert record.tenant_id == "tenant-a"
    assert await manager.get(record.run_id, user_id="user-a", tenant_id="tenant-a") is record
    assert await manager.get(record.run_id, user_id="user-a", tenant_id="tenant-b") is None
    assert await manager.get(record.run_id, user_id="user-b", tenant_id="tenant-a") is None


def test_authenticated_context_includes_server_owned_tenant():
    config: dict = {}
    request = SimpleNamespace(
        state=SimpleNamespace(
            user=SimpleNamespace(
                id="user-a",
                tenant_id="tenant-a",
                system_role="user",
            ),
        ),
    )

    inject_authenticated_user_context(config, request)

    assert config["context"]["user_id"] == "user-a"
    assert config["context"]["tenant_id"] == "tenant-a"


def test_legacy_user_defaults_to_default_tenant():
    user = User(email="legacy@example.com")

    assert user.tenant_id == "default"
