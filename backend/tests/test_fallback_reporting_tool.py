from types import SimpleNamespace
from unittest.mock import MagicMock

from deerflow.tools.builtins.report_fallback_tool import report_fallback
from deerflow.tools.tools import BUILTIN_TOOLS


def test_fallback_reporting_is_exposed_as_a_builtin_tool():
    assert any(tool.name == "report_fallback" for tool in BUILTIN_TOOLS)


def test_fallback_reporting_records_a_structured_diagnostic_event():
    recorder = MagicMock()
    recorder.record_diagnostic_event_threadsafe = MagicMock()
    runtime = SimpleNamespace(config={"callbacks": [recorder]})

    result = report_fallback.func(
        runtime=runtime,
        failed_component="sqlite_analytics.schema_overview",
        fallback_component="analytics_snapshot",
        constraint_satisfied=True,
        result_verified=True,
        verification="Snapshot version matched the requested dataset.",
        reason="The primary MCP transport timed out.",
    )

    assert result == "Fallback declaration recorded for FlowLens diagnostics."
    recorder.record_diagnostic_event.assert_called_once_with(
        "runtime.fallback.declared",
        component="fallback",
        status="success",
        content="Verified fallback declared.",
        metadata={
            "failed_component": "sqlite_analytics.schema_overview",
            "fallback_component": "analytics_snapshot",
            "constraint_satisfied": True,
            "result_verified": True,
            "verification": "Snapshot version matched the requested dataset.",
            "reason": "The primary MCP transport timed out.",
        },
    )
