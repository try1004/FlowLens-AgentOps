"""FlowLens Memory injection and update queue diagnostics tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from deerflow.agents.memory.queue import MemoryUpdateQueue
from deerflow.agents.middlewares.dynamic_context_middleware import DynamicContextMiddleware
from deerflow.agents.middlewares.memory_middleware import MemoryMiddleware
from deerflow.config.memory_config import MemoryConfig


def _recorder() -> MagicMock:
    recorder = MagicMock()
    recorder.record_diagnostic_event = MagicMock()
    recorder.record_diagnostic_event_threadsafe = MagicMock()
    return recorder


def _runtime(recorder: MagicMock) -> SimpleNamespace:
    return SimpleNamespace(
        context={"thread_id": "thread-1", "run_id": "run-1"},
        config={"callbacks": [recorder]},
    )


@pytest.mark.anyio
async def test_memory_injection_records_size_without_content():
    recorder = _recorder()
    middleware = DynamicContextMiddleware()
    state = {"messages": [HumanMessage(content="hello", id="msg-1")]}

    with patch(
        "deerflow.agents.lead_agent.prompt._get_memory_context",
        return_value="<memory>private memory</memory>",
    ):
        result = await middleware.abefore_agent(state, _runtime(recorder))

    assert result is not None
    calls = recorder.record_diagnostic_event.call_args_list
    assert [call.args[0] for call in calls] == ["memory.inject.start", "memory.inject.end"]
    assert calls[-1].kwargs["metadata"]["has_memory"] is True
    assert calls[-1].kwargs["metadata"]["memory_chars"] > 0
    assert "private memory" not in str(calls)


@pytest.mark.anyio
async def test_memory_injection_records_skipped_when_memory_is_disabled():
    recorder = _recorder()
    app_config = SimpleNamespace(memory=SimpleNamespace(injection_enabled=False))
    middleware = DynamicContextMiddleware(app_config=app_config)
    state = {"messages": [HumanMessage(content="hello", id="msg-1")]}

    result = await middleware.abefore_agent(state, _runtime(recorder))

    assert result is not None
    call = recorder.record_diagnostic_event.call_args_list[-1]
    assert call.args[0] == "memory.inject.skipped"
    assert call.kwargs["metadata"]["reason"] == "disabled"


def test_memory_after_agent_records_queued_and_passes_recorder():
    recorder = _recorder()
    queue = MagicMock()
    config = MemoryConfig(enabled=True)
    middleware = MemoryMiddleware(agent_name="lead_agent", memory_config=config)
    state = {
        "messages": [
            HumanMessage(content="private conversation", id="human-1"),
            AIMessage(content="answer", id="ai-1"),
        ]
    }

    with (
        patch("deerflow.agents.middlewares.memory_middleware.get_memory_queue", return_value=queue),
        patch("deerflow.agents.middlewares.memory_middleware.get_effective_user_id", return_value="user-1"),
    ):
        middleware.after_agent(state, _runtime(recorder))

    queue.add.assert_called_once()
    kwargs = queue.add.call_args.kwargs
    assert kwargs["diagnostic_recorder"] is recorder
    assert kwargs["diagnostic_span_id"].startswith("memory-update:thread-1:")
    call = recorder.record_diagnostic_event.call_args_list[-1]
    assert call.args[0] == "memory.update.queued"
    assert "private conversation" not in str(call)


def test_memory_queue_preserves_diagnostic_context_when_debouncing():
    recorder = _recorder()
    queue = MemoryUpdateQueue()

    with (
        patch("deerflow.agents.memory.queue.get_memory_config", return_value=MemoryConfig(enabled=True)),
        patch.object(queue, "_reset_timer"),
    ):
        queue.add(
            thread_id="thread-1",
            messages=["first"],
            diagnostic_recorder=recorder,
            diagnostic_span_id="memory-1",
        )
        queue.add(thread_id="thread-1", messages=["second"])

    assert queue.pending_count == 1
    assert queue._queue[0].messages == ["second"]
    assert queue._queue[0].diagnostic_recorder is recorder
    assert queue._queue[0].diagnostic_span_id == "memory-1"


def test_memory_queue_records_start_and_end_from_background_thread():
    recorder = _recorder()
    queue = MemoryUpdateQueue()
    updater = MagicMock()
    updater.update_memory.return_value = True

    with (
        patch("deerflow.agents.memory.queue.get_memory_config", return_value=MemoryConfig(enabled=True)),
        patch.object(queue, "_reset_timer"),
        patch("deerflow.agents.memory.updater.MemoryUpdater", return_value=updater),
    ):
        queue.add(
            thread_id="thread-1",
            messages=["private conversation"],
            diagnostic_recorder=recorder,
            diagnostic_span_id="memory-1",
        )
        queue.flush()

    calls = recorder.record_diagnostic_event_threadsafe.call_args_list
    assert [call.args[0] for call in calls] == ["memory.update.start", "memory.update.end"]
    assert calls[-1].kwargs["status"] == "success"
    assert "private conversation" not in str(calls)


def test_memory_queue_records_skipped_update_result():
    recorder = _recorder()
    queue = MemoryUpdateQueue()
    updater = MagicMock()
    updater.update_memory.return_value = False

    with (
        patch("deerflow.agents.memory.queue.get_memory_config", return_value=MemoryConfig(enabled=True)),
        patch.object(queue, "_reset_timer"),
        patch("deerflow.agents.memory.updater.MemoryUpdater", return_value=updater),
    ):
        queue.add(
            thread_id="thread-1",
            messages=["private conversation"],
            diagnostic_recorder=recorder,
            diagnostic_span_id="memory-1",
        )
        queue.flush()

    call = recorder.record_diagnostic_event_threadsafe.call_args_list[-1]
    assert call.args[0] == "memory.update.end"
    assert call.kwargs["status"] == "skipped"
    assert "private conversation" not in str(call)


def test_memory_queue_records_error_without_message_content():
    recorder = _recorder()
    queue = MemoryUpdateQueue()
    updater = MagicMock()
    updater.update_memory.side_effect = RuntimeError("private conversation")

    with (
        patch("deerflow.agents.memory.queue.get_memory_config", return_value=MemoryConfig(enabled=True)),
        patch.object(queue, "_reset_timer"),
        patch("deerflow.agents.memory.updater.MemoryUpdater", return_value=updater),
    ):
        queue.add(
            thread_id="thread-1",
            messages=["private conversation"],
            diagnostic_recorder=recorder,
            diagnostic_span_id="memory-1",
        )
        queue.flush()

    calls = recorder.record_diagnostic_event_threadsafe.call_args_list
    assert [call.args[0] for call in calls] == ["memory.update.start", "memory.update.error"]
    assert calls[-1].kwargs["metadata"]["error_type"] == "RuntimeError"
    assert "private conversation" not in str(calls)
