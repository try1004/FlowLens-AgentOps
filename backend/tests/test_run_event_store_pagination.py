"""Tests for paginated list_messages_by_run across all RunEventStore backends."""

import pytest

from deerflow.runtime.events.store.memory import MemoryRunEventStore


@pytest.fixture
def base_store():
    return MemoryRunEventStore()


@pytest.mark.anyio
async def test_list_messages_by_run_default_returns_all(base_store):
    store = base_store
    for i in range(7):
        await store.put(
            thread_id="t1",
            run_id="run-a",
            event_type="human_message" if i % 2 == 0 else "ai_message",
            category="message",
            content=f"msg-a-{i}",
        )
    for i in range(3):
        await store.put(
            thread_id="t1",
            run_id="run-b",
            event_type="human_message",
            category="message",
            content=f"msg-b-{i}",
        )
    await store.put(thread_id="t1", run_id="run-a", event_type="tool_call", category="trace", content="trace")

    msgs = await store.list_messages_by_run("t1", "run-a")
    assert len(msgs) == 7
    assert all(m["category"] == "message" for m in msgs)
    assert all(m["run_id"] == "run-a" for m in msgs)


@pytest.mark.anyio
async def test_list_messages_by_run_with_limit(base_store):
    store = base_store
    for i in range(7):
        await store.put(
            thread_id="t1",
            run_id="run-a",
            event_type="human_message" if i % 2 == 0 else "ai_message",
            category="message",
            content=f"msg-a-{i}",
        )

    msgs = await store.list_messages_by_run("t1", "run-a", limit=3)
    assert len(msgs) == 3
    seqs = [m["seq"] for m in msgs]
    assert seqs == sorted(seqs)


@pytest.mark.anyio
async def test_list_messages_by_run_after_seq(base_store):
    store = base_store
    for i in range(7):
        await store.put(
            thread_id="t1",
            run_id="run-a",
            event_type="human_message" if i % 2 == 0 else "ai_message",
            category="message",
            content=f"msg-a-{i}",
        )

    all_msgs = await store.list_messages_by_run("t1", "run-a")
    cursor_seq = all_msgs[2]["seq"]
    msgs = await store.list_messages_by_run("t1", "run-a", after_seq=cursor_seq, limit=50)
    assert all(m["seq"] > cursor_seq for m in msgs)
    assert len(msgs) == 4


@pytest.mark.anyio
async def test_list_messages_by_run_before_seq(base_store):
    store = base_store
    for i in range(7):
        await store.put(
            thread_id="t1",
            run_id="run-a",
            event_type="human_message" if i % 2 == 0 else "ai_message",
            category="message",
            content=f"msg-a-{i}",
        )

    all_msgs = await store.list_messages_by_run("t1", "run-a")
    cursor_seq = all_msgs[4]["seq"]
    msgs = await store.list_messages_by_run("t1", "run-a", before_seq=cursor_seq, limit=50)
    assert all(m["seq"] < cursor_seq for m in msgs)
    assert len(msgs) == 4


@pytest.mark.anyio
async def test_list_messages_by_run_does_not_include_other_run(base_store):
    store = base_store
    for i in range(7):
        await store.put(
            thread_id="t1",
            run_id="run-a",
            event_type="human_message",
            category="message",
            content=f"msg-a-{i}",
        )
    for i in range(3):
        await store.put(
            thread_id="t1",
            run_id="run-b",
            event_type="human_message",
            category="message",
            content=f"msg-b-{i}",
        )

    msgs = await store.list_messages_by_run("t1", "run-b")
    assert len(msgs) == 3
    assert all(m["run_id"] == "run-b" for m in msgs)


@pytest.mark.anyio
async def test_list_messages_by_run_empty_run(base_store):
    store = base_store
    msgs = await store.list_messages_by_run("t1", "nonexistent")
    assert msgs == []


async def _seed_trace_events(store):
    for index in range(5):
        await store.put(
            thread_id="t1",
            run_id="run-a",
            event_type="tool.start" if index % 2 == 0 else "tool.end",
            category="trace",
            content=str(index),
        )
    await store.put(thread_id="t1", run_id="run-b", event_type="tool.start", category="trace")


@pytest.mark.anyio
async def test_memory_list_events_supports_forward_and_backward_cursors():
    store = MemoryRunEventStore()
    await _seed_trace_events(store)

    forward = await store.list_events("t1", "run-a", after_seq=2, limit=2)
    backward = await store.list_events("t1", "run-a", before_seq=5, limit=2)

    assert [event["seq"] for event in forward] == [3, 4]
    assert [event["seq"] for event in backward] == [3, 4]


@pytest.mark.anyio
async def test_jsonl_list_events_supports_forward_cursor(tmp_path):
    from deerflow.runtime.events.store.jsonl import JsonlRunEventStore

    store = JsonlRunEventStore(base_dir=tmp_path / "events")
    await _seed_trace_events(store)

    events = await store.list_events("t1", "run-a", event_types=["tool.start"], after_seq=1, limit=2)

    assert [event["seq"] for event in events] == [3, 5]


@pytest.mark.anyio
async def test_db_list_events_supports_forward_cursor(tmp_path):
    from deerflow.persistence.engine import close_engine, get_session_factory, init_engine
    from deerflow.runtime.events.store.db import DbRunEventStore

    url = f"sqlite+aiosqlite:///{tmp_path / 'events.db'}"
    await init_engine("sqlite", url=url, sqlite_dir=str(tmp_path))
    try:
        store = DbRunEventStore(get_session_factory())
        await _seed_trace_events(store)

        events = await store.list_events("t1", "run-a", after_seq=2, limit=2)

        assert [event["seq"] for event in events] == [3, 4]
    finally:
        await close_engine()
