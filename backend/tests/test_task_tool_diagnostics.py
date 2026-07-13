"""FlowLens Subagent lifecycle instrumentation tests."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from deerflow.subagents.config import SubagentConfig

task_tool_module = importlib.import_module("deerflow.tools.builtins.task_tool")


def _runtime(recorder: MagicMock) -> SimpleNamespace:
    return SimpleNamespace(
        state={"sandbox": None, "thread_data": None},
        context={"thread_id": "thread-1"},
        config={
            "callbacks": [recorder],
            "metadata": {"model_name": "test-model", "trace_id": "trace-1"},
        },
    )


async def _invoke_task_tool(**kwargs) -> str:
    coroutine = getattr(task_tool_module.task_tool, "coroutine", None)
    if coroutine is not None:
        return await coroutine(**kwargs)
    return await task_tool_module.task_tool.func(**kwargs)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status_name", "event_type"),
    [
        ("COMPLETED", "subagent.end"),
        ("FAILED", "subagent.error"),
        ("TIMED_OUT", "subagent.timeout"),
        ("CANCELLED", "subagent.cancelled"),
    ],
)
async def test_task_tool_records_terminal_subagent_event(monkeypatch, status_name, event_type):
    recorder = MagicMock()
    recorder.record_diagnostic_event = MagicMock()
    recorder.record_diagnostic_event_threadsafe = MagicMock()
    config = SubagentConfig(
        name="general-purpose",
        description="General helper",
        system_prompt="You help.",
        timeout_seconds=10,
    )
    statuses = SimpleNamespace(
        COMPLETED=SimpleNamespace(value="completed"),
        FAILED=SimpleNamespace(value="failed"),
        TIMED_OUT=SimpleNamespace(value="timed_out"),
        CANCELLED=SimpleNamespace(value="cancelled"),
    )
    status = getattr(statuses, status_name)
    result = SimpleNamespace(
        task_id="tc-1",
        trace_id="trace-1",
        status=status,
        result="private final result" if status is statuses.COMPLETED else None,
        error="Bearer private-error" if status is not statuses.COMPLETED else None,
        ai_messages=[],
        token_usage_records=[],
        usage_reported=False,
    )

    class _Executor:
        def __init__(self, **kwargs):
            pass

        def execute_async(self, prompt, task_id=None):
            assert recorder.record_diagnostic_event.call_args_list[-1].args[0] == "subagent.start"
            assert "private delegated prompt" not in str(recorder.record_diagnostic_event.call_args_list)
            return task_id

    monkeypatch.setattr(task_tool_module, "SubagentExecutor", _Executor)
    monkeypatch.setattr(task_tool_module, "SubagentStatus", statuses)
    monkeypatch.setattr(task_tool_module, "get_subagent_config", lambda _: config)
    monkeypatch.setattr(task_tool_module, "get_available_subagent_names", lambda: ["general-purpose"])
    monkeypatch.setattr(task_tool_module, "get_background_task_result", lambda _: result)
    monkeypatch.setattr(task_tool_module, "get_stream_writer", lambda: lambda event: None)
    monkeypatch.setattr(task_tool_module, "cleanup_background_task", lambda _: None)
    monkeypatch.setattr("deerflow.tools.get_available_tools", lambda **kwargs: [])

    await _invoke_task_tool(
        runtime=_runtime(recorder),
        description="Research docs",
        prompt="private delegated prompt",
        subagent_type="general-purpose",
        tool_call_id="tc-1",
    )

    calls = recorder.record_diagnostic_event.call_args_list
    assert [call.args[0] for call in calls] == ["subagent.start", event_type]
    assert calls[0].kwargs["span_id"] == "subagent:tc-1"
    assert calls[1].kwargs["span_id"] == "subagent:tc-1"
    assert calls[1].kwargs["duration_ms"] >= 0
    assert "private final result" not in str(calls)
    assert "private-error" not in str(calls)
