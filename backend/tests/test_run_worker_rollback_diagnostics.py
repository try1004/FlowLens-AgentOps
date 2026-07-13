"""FlowLens checkpoint rollback lifecycle tests."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from deerflow.runtime.diagnostics.timeline import build_timeline
from deerflow.runtime.events.store.memory import MemoryRunEventStore
from deerflow.runtime.runs.manager import RunManager
from deerflow.runtime.runs.worker import RunContext, run_agent


def _bridge() -> SimpleNamespace:
    return SimpleNamespace(publish=AsyncMock(), publish_end=AsyncMock(), cleanup=AsyncMock())


async def _run_rollback(*, rollback_error: Exception | None = None, cancel_task: bool = False):
    run_manager = RunManager()
    record = await run_manager.create("thread-1")
    record.abort_action = "rollback"
    event_store = MemoryRunEventStore()
    checkpointer = SimpleNamespace(
        aget_tuple=AsyncMock(return_value=None),
        adelete_thread=AsyncMock(side_effect=rollback_error),
    )

    class _Agent:
        async def astream(self, graph_input, config=None, stream_mode=None, subgraphs=False):
            if cancel_task:
                raise asyncio.CancelledError
            record.abort_event.set()
            yield {"messages": []}

    await run_agent(
        _bridge(),
        run_manager,
        record,
        ctx=RunContext(
            checkpointer=checkpointer,
            event_store=event_store,
            run_events_config=SimpleNamespace(track_token_usage=True),
        ),
        agent_factory=lambda **kwargs: _Agent(),
        graph_input={},
        config={},
    )
    await asyncio.sleep(0)
    return await event_store.list_events("thread-1", record.run_id)


@pytest.mark.anyio
@pytest.mark.parametrize("cancel_task", [False, True])
async def test_successful_rollback_records_start_and_end(cancel_task):
    events = await _run_rollback(cancel_task=cancel_task)
    rollback_events = [event for event in events if event["event_type"].startswith("checkpoint.rollback.")]

    assert [event["event_type"] for event in rollback_events] == [
        "checkpoint.rollback.start",
        "checkpoint.rollback.end",
    ]
    assert rollback_events[0]["metadata"]["span_id"] == rollback_events[1]["metadata"]["span_id"]
    timeline = build_timeline(rollback_events)
    assert [item["phase"] for item in timeline] == ["runtime", "runtime"]


@pytest.mark.anyio
async def test_failed_rollback_records_error_without_hiding_original_cancel():
    events = await _run_rollback(rollback_error=RuntimeError("restore failed"), cancel_task=True)
    rollback_events = [event for event in events if event["event_type"].startswith("checkpoint.rollback.")]

    assert [event["event_type"] for event in rollback_events] == [
        "checkpoint.rollback.start",
        "checkpoint.rollback.error",
    ]
    assert rollback_events[-1]["metadata"]["error_type"] == "RuntimeError"
    assert "restore failed" not in str(rollback_events)
