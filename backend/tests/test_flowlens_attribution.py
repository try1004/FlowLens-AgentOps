from types import SimpleNamespace

from deerflow.runtime.diagnostics.attribution import attribute_failure


def _record(status="error", error="boom", abort_action="interrupt"):
    return SimpleNamespace(status=SimpleNamespace(value=status), error=error, abort_action=abort_action)


def _item(seq, phase, event_type, status="error", summary="evidence", metadata=None):
    return {
        "seq": seq,
        "phase": phase,
        "event_type": event_type,
        "status": status,
        "summary": summary,
        "metadata": metadata or {},
    }


def test_successful_run_has_no_failure():
    result = attribute_failure(_record(status="success", error=None), [])

    assert result["category"] == "NONE"
    assert result["confidence"] == 1.0
    assert result["evidence"] == []


def test_successful_run_with_mcp_tool_error_keeps_the_mcp_incident_as_root_cause():
    timeline = [
        _item(
            6,
            "mcp",
            "mcp.tool.error",
            summary="SQLite Analytics MCP rejected the tool call: ValueError",
        )
    ]

    result = attribute_failure(_record(status="success", error=None), timeline)

    assert result["primary_cause"] == "MCP_TOOL_ERROR"
    assert result["evidence"][0]["seq"] == 6


def test_verified_constraint_satisfying_fallback_clears_mcp_root_cause():
    timeline = [
        _item(6, "mcp", "mcp.tool.error", summary="SQLite MCP failed", metadata={"server_name": "sqlite_analytics", "tool_name": "schema_overview"}),
        _item(7, "tool", "tool.end", status="success", summary="Read snapshot", metadata={"tool_name": "analytics_snapshot"}),
        _item(
            8,
            "runtime",
            "runtime.fallback.declared",
            status="success",
            summary="Verified analytics fallback",
            metadata={
                "failed_component": "sqlite_analytics.schema_overview",
                "fallback_component": "analytics_snapshot",
                "constraint_satisfied": True,
                "result_verified": True,
                "verification": "Snapshot version matched the requested dataset.",
            },
        ),
    ]

    result = attribute_failure(_record(status="success", error=None), timeline)

    assert result["primary_cause"] == "NONE"


def test_constraint_violating_fallback_does_not_clear_mcp_root_cause():
    timeline = [
        _item(6, "mcp", "mcp.tool.error", summary="SQLite MCP failed", metadata={"server_name": "sqlite_analytics", "tool_name": "schema_overview"}),
        _item(7, "tool", "tool.end", status="success", summary="Read snapshot", metadata={"tool_name": "analytics_snapshot"}),
        _item(
            8,
            "runtime",
            "runtime.fallback.declared",
            status="success",
            summary="Fallback cannot satisfy the request",
            metadata={
                "failed_component": "sqlite_analytics.schema_overview",
                "fallback_component": "analytics_snapshot",
                "constraint_satisfied": False,
                "result_verified": True,
                "verification": "Snapshot version matched the requested dataset.",
            },
        ),
    ]

    result = attribute_failure(_record(status="success", error=None), timeline)

    assert result["primary_cause"] == "MCP_TOOL_ERROR"


def test_rollback_takes_priority_over_tool_error():
    timeline = [_item(2, "tool", "tool.error", summary="bash failed")]

    result = attribute_failure(_record(status="error", error="Rolled back by user", abort_action="rollback"), timeline)

    assert result["category"] == "CHECKPOINT_ROLLBACK"
    assert result["primary_cause"] == "CHECKPOINT_ROLLBACK"
    assert result["phase"] == "runtime"
    assert result["contributing_causes"][0]["category"] == "TOOL_ERROR"


def test_guardrail_denial_takes_priority_over_tool_error():
    timeline = [
        _item(1, "middleware", "middleware:guardrail", summary="denied", metadata={"reason": "blocked"}),
        _item(2, "tool", "tool.error", summary="tool blocked"),
    ]

    result = attribute_failure(_record(), timeline)

    assert result["category"] == "GUARDRAIL_DENIED"
    assert result["evidence"][0]["seq"] == 1


def test_subagent_timeout_detected_from_summary():
    timeline = [_item(3, "subagent", "subagent.error", summary="Task timed out after 5 minutes")]

    result = attribute_failure(_record(), timeline)

    assert result["category"] == "SUBAGENT_TIMEOUT"
    assert "timed out" in result["root_cause"].lower()


def test_tool_error_detected():
    timeline = [_item(4, "tool", "tool.error", summary="exit code 1")]

    result = attribute_failure(_record(), timeline)

    assert result["category"] == "TOOL_ERROR"
    assert result["phase"] == "tool"


def test_model_error_detected():
    timeline = [_item(5, "model", "llm.error", summary="provider unavailable")]

    result = attribute_failure(_record(), timeline)

    assert result["category"] == "MODEL_ERROR"


def test_unknown_runtime_error_when_no_specific_evidence():
    result = attribute_failure(_record(status="error", error="boom"), [])

    assert result["category"] == "UNKNOWN_RUNTIME_ERROR"
    assert result["evidence"][0]["summary"] == "boom"


def test_mcp_auth_takes_priority_over_mcp_tool_error():
    timeline = [
        _item(1, "mcp", "mcp.oauth.error", summary="401 unauthorized"),
        _item(2, "mcp", "mcp.tool.error", summary="search failed"),
    ]

    result = attribute_failure(_record(), timeline)

    assert result["primary_cause"] == "MCP_AUTH_ERROR"
    assert result["contributing_causes"][0]["category"] == "MCP_TOOL_ERROR"
