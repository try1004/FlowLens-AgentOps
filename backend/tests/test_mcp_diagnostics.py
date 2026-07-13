"""FlowLens MCP tool and session diagnostics tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import StructuredTool
from pydantic import BaseModel

from deerflow.mcp.session_pool import MCPSessionPool
from deerflow.mcp.tools import _make_session_pool_tool, get_mcp_tools


class _Args(BaseModel):
    query: str


@pytest.mark.anyio
async def test_acquire_session_reports_reuse():
    pool = MCPSessionPool()
    session = AsyncMock()
    context_manager = MagicMock()
    context_manager.__aenter__ = AsyncMock(return_value=session)
    context_manager.__aexit__ = AsyncMock(return_value=False)
    connection = {"transport": "stdio", "command": "x", "args": []}

    with patch("langchain_mcp_adapters.sessions.create_session", return_value=context_manager):
        first, first_reused = await pool.acquire_session("github", "thread-1", connection)
        second, second_reused = await pool.acquire_session("github", "thread-1", connection)

    assert first is second
    assert first_reused is False
    assert second_reused is True
    await pool.close_all()


@pytest.mark.anyio
async def test_loaded_mcp_tools_have_safe_diagnostic_metadata():
    http_tool = StructuredTool(
        name="github_search",
        description="Search",
        args_schema=_Args,
        coroutine=AsyncMock(),
        metadata={"Authorization": "Bearer secret-token", "safe_label": "docs"},
    )
    client = MagicMock()
    client.get_tools = AsyncMock(return_value=[http_tool])
    extensions = MagicMock(model_extra={})
    servers = {
        "github": {
            "transport": "http",
            "url": "https://mcp.example.test",
            "headers": {"Authorization": "Bearer secret-token"},
        }
    }

    with (
        patch("langchain_mcp_adapters.client.MultiServerMCPClient", return_value=client),
        patch("deerflow.mcp.tools.ExtensionsConfig.from_file", return_value=extensions),
        patch("deerflow.mcp.tools.build_servers_config", return_value=servers),
        patch("deerflow.mcp.tools.get_initial_oauth_headers", new_callable=AsyncMock, return_value={}),
        patch("deerflow.mcp.tools.build_oauth_tool_interceptor", return_value=None),
    ):
        tools = await get_mcp_tools()

    assert tools[0].metadata["mcp_server"] == "github"
    assert tools[0].metadata["mcp_tool"] == "search"
    assert tools[0].metadata["mcp_transport"] == "http"
    assert tools[0].metadata["safe_label"] == "docs"
    assert "Authorization" not in str(tools[0].metadata)
    assert "secret-token" not in str(tools[0].metadata)


@pytest.mark.anyio
@pytest.mark.parametrize(("reused", "event_type"), [(False, "mcp.session.start"), (True, "mcp.session.reused")])
async def test_stdio_wrapper_records_session_acquisition_without_arguments(reused, event_type):
    session = AsyncMock()
    session.call_tool = AsyncMock(return_value=ToolMessage(content="ok", tool_call_id="tc-1"))
    pool = SimpleNamespace(acquire_session=AsyncMock(return_value=(session, reused)))
    recorder = MagicMock()
    recorder.record_diagnostic_event = MagicMock()
    recorder.record_diagnostic_event_threadsafe = MagicMock()
    runtime = SimpleNamespace(
        context={"thread_id": "thread-1"},
        config={"callbacks": [recorder]},
    )
    original = StructuredTool(
        name="github_search",
        description="Search",
        args_schema=_Args,
        coroutine=AsyncMock(),
    )

    with patch("deerflow.mcp.tools.get_session_pool", return_value=pool):
        wrapped = _make_session_pool_tool(
            original,
            "github",
            {"transport": "stdio", "command": "x", "env": {"TOKEN": "private"}},
        )
        await wrapped.coroutine(runtime=runtime, query="private query")

    call = recorder.record_diagnostic_event.call_args_list[-1]
    assert call.args[0] == event_type
    assert call.kwargs["metadata"]["server_name"] == "github"
    assert "private query" not in str(call)
    assert "TOKEN" not in str(call)
