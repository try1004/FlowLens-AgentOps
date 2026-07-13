"""FlowLens diagnostic recorder and Tool callback tests."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from langchain_core.callbacks import AsyncCallbackManager

from deerflow.runtime.diagnostics.emitter import find_diagnostic_recorder
from deerflow.runtime.events.store.memory import MemoryRunEventStore
from deerflow.runtime.journal import RunJournal


def _runtime(callbacks):
    return SimpleNamespace(config={"callbacks": callbacks})


class _OtherHandler:
    pass


def test_find_diagnostic_recorder_unwraps_callback_manager():
    recorder = MagicMock()
    recorder.record_diagnostic_event = MagicMock()
    recorder.record_diagnostic_event_threadsafe = MagicMock()
    manager = AsyncCallbackManager(handlers=[_OtherHandler(), recorder])

    assert find_diagnostic_recorder(_runtime(manager)) is recorder


def test_find_diagnostic_recorder_supports_list_and_rejects_partial_handler():
    recorder = MagicMock()
    recorder.record_diagnostic_event = MagicMock()
    recorder.record_diagnostic_event_threadsafe = MagicMock()
    partial = SimpleNamespace(record_diagnostic_event=MagicMock())

    assert find_diagnostic_recorder(_runtime([partial, recorder])) is recorder
    assert find_diagnostic_recorder(_runtime([partial])) is None
    assert find_diagnostic_recorder(None) is None


@pytest.mark.anyio
async def test_record_diagnostic_event_persists_structured_metadata():
    store = MemoryRunEventStore()
    journal = RunJournal("run-1", "thread-1", store, flush_threshold=20)

    journal.record_diagnostic_event(
        "subagent.start",
        component="researcher",
        status="running",
        span_id="sub-1",
        parent_span_id="task-1",
        duration_ms=12,
        metadata={"subagent_type": "researcher"},
    )
    await journal.flush()

    event = (await store.list_events("thread-1", "run-1"))[0]
    assert event["event_type"] == "subagent.start"
    assert event["category"] == "trace"
    assert event["metadata"] == {
        "schema_version": 1,
        "component": "researcher",
        "status": "running",
        "span_id": "sub-1",
        "parent_span_id": "task-1",
        "duration_ms": 12,
        "subagent_type": "researcher",
    }


@pytest.mark.anyio
async def test_record_diagnostic_event_threadsafe_writes_on_owner_loop():
    store = MemoryRunEventStore()
    journal = RunJournal("run-1", "thread-1", store, flush_threshold=20)

    await asyncio.to_thread(
        journal.record_diagnostic_event_threadsafe,
        "memory.update.end",
        component="memory_updater",
        status="success",
        span_id="memory-1",
        duration_ms=5,
    )

    events = []
    for _ in range(20):
        events = await store.list_events("thread-1", "run-1")
        if events:
            break
        await asyncio.sleep(0.01)

    assert [event["event_type"] for event in events] == ["memory.update.end"]
    assert events[0]["metadata"]["span_id"] == "memory-1"
