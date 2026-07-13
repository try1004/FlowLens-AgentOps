"""FlowLens MCP tool and session diagnostics tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import StructuredTool
from pydantic import BaseModel

from deerflow.config.extensions_config import ExtensionsConfig
from deerflow.mcp.oauth import build_oauth_tool_interceptor
from deerflow.mcp.session_pool import MCPSessionPool
from deerflow.mcp.tools import _make_session_pool_tool, get_mcp_tools


class _Args(BaseModel):
    query: str


def _oauth_config() -> ExtensionsConfig:
    return ExtensionsConfig.model_validate(
        {
            "mcpServers": {
                "github": {
                    "enabled": True,
                    "type": "http",
                    "url": "https://mcp.example.test",
                    "oauth": {
                        "enabled": True,
                        "token_url": "https://auth.example.test/token",
                        "grant_type": "client_credentials",
                        "client_id": "client-id",
                        "client_secret": "client-secret-value",
                    },
                }
            }
        }
    )


class _OAuthRequest:
    def __init__(self, runtime, headers=None):
        self.server_name = "github"
        self.runtime = runtime
        self.headers = headers or {}

    def override(self, **kwargs):
        return _OAuthRequest(self.runtime, kwargs.get("headers"))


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


@pytest.mark.anyio
async def test_oauth_refresh_events_never_contain_token(monkeypatch):
    recorder = MagicMock()
    recorder.record_diagnostic_event = MagicMock()
    recorder.record_diagnostic_event_threadsafe = MagicMock()
    runtime = SimpleNamespace(config={"callbacks": [recorder]})

    class _Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"access_token": "access-token-value", "token_type": "Bearer", "expires_in": 3600}

    client = AsyncMock()
    client.post = AsyncMock(return_value=_Response())
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr("httpx.AsyncClient", lambda **kwargs: client)
    interceptor = build_oauth_tool_interceptor(_oauth_config())

    assert interceptor is not None
    await interceptor(_OAuthRequest(runtime), AsyncMock(return_value="ok"))

    calls = recorder.record_diagnostic_event.call_args_list
    assert [call.args[0] for call in calls] == ["mcp.oauth.refresh", "mcp.oauth.refresh"]
    assert [call.kwargs["status"] for call in calls] == ["running", "success"]
    rendered = str(calls)
    assert "access-token-value" not in rendered
    assert "client-secret-value" not in rendered


@pytest.mark.anyio
async def test_oauth_error_records_error_type_not_secret(monkeypatch):
    recorder = MagicMock()
    recorder.record_diagnostic_event = MagicMock()
    recorder.record_diagnostic_event_threadsafe = MagicMock()
    runtime = SimpleNamespace(config={"callbacks": [recorder]})
    request = httpx.Request("POST", "https://auth.example.test/token")
    response = httpx.Response(401, request=request)
    failure = httpx.HTTPStatusError("Bearer access-token-value", request=request, response=response)

    client = AsyncMock()
    client.post = AsyncMock(side_effect=failure)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr("httpx.AsyncClient", lambda **kwargs: client)
    interceptor = build_oauth_tool_interceptor(_oauth_config())

    assert interceptor is not None
    with pytest.raises(httpx.HTTPStatusError):
        await interceptor(_OAuthRequest(runtime), AsyncMock(return_value="ok"))

    call = recorder.record_diagnostic_event.call_args_list[-1]
    assert call.args[0] == "mcp.oauth.error"
    assert call.kwargs["metadata"]["error_type"] == "HTTPStatusError"
    assert "access-token-value" not in str(call)
    assert "client-secret-value" not in str(call)
