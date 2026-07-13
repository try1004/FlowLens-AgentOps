"""Failure attribution for FlowLens diagnostics."""

from __future__ import annotations

from typing import Any


def _status(record: Any | None) -> str:
    if record is None:
        return "unknown"
    raw = getattr(record, "status", None)
    return str(getattr(raw, "value", raw) or "unknown")


def _evidence(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "seq": item.get("seq"),
        "event_type": item.get("event_type"),
        "summary": item.get("summary"),
    }


def _result(
    category: str,
    phase: str,
    confidence: float,
    root_cause: str,
    evidence: list[dict[str, Any]],
    suggested_action: str,
) -> dict[str, Any]:
    return {
        "category": category,
        "phase": phase,
        "confidence": confidence,
        "root_cause": root_cause,
        "evidence": evidence,
        "suggested_action": suggested_action,
    }


def _find(timeline: list[dict[str, Any]], predicate) -> dict[str, Any] | None:
    for item in timeline:
        if predicate(item):
            return item
    return None


def _contains(item: dict[str, Any], text: str) -> bool:
    needle = text.lower()
    return needle in str(item.get("event_type", "")).lower() or needle in str(item.get("summary", "")).lower()


def attribute_failure(record: Any | None, timeline: list[dict[str, Any]]) -> dict[str, Any]:
    """Classify a run failure from status and normalized timeline evidence."""

    status = _status(record)
    if status == "success":
        return _result("NONE", "runtime", 1.0, "Run completed successfully.", [], "No action required.")

    abort_action = getattr(record, "abort_action", None) if record is not None else None
    error = str(getattr(record, "error", "") or "")

    if abort_action == "rollback" or "rolled back" in error.lower():
        return _result(
            "CHECKPOINT_ROLLBACK",
            "runtime",
            0.95,
            "Run was cancelled with checkpoint rollback.",
            [{"seq": None, "event_type": "run.rollback", "summary": error or "rollback"}],
            "Inspect the pre-run checkpoint and the cancel action that requested rollback.",
        )

    if status == "interrupted":
        return _result(
            "USER_INTERRUPTED",
            "runtime",
            0.9,
            "Run was interrupted before normal completion.",
            [{"seq": None, "event_type": "run.interrupted", "summary": error or "interrupted"}],
            "Check whether the user stopped the run or the client connection cancelled execution.",
        )

    guardrail = _find(
        timeline,
        lambda item: item.get("phase") == "middleware"
        and ("guardrail" in str(item.get("event_type", "")).lower() or "guardrail" in str(item.get("component", "")).lower()),
    )
    if guardrail is not None:
        return _result("GUARDRAIL_DENIED", "middleware", 0.9, "A guardrail policy denied a tool call.", [_evidence(guardrail)], "Review the guardrail policy and denied tool arguments.")

    loop = _find(timeline, lambda item: _contains(item, "loop"))
    if loop is not None:
        return _result("LOOP_DETECTED", "middleware", 0.88, "Loop detection stopped repeated Agent behavior.", [_evidence(loop)], "Inspect repeated tool calls and tighten prompt or tool-selection constraints.")

    subagent_timeout = _find(
        timeline,
        lambda item: item.get("phase") == "subagent"
        and ("timeout" in str(item.get("summary", "")).lower() or "timed out" in str(item.get("summary", "")).lower()),
    )
    if subagent_timeout is not None:
        return _result("SUBAGENT_TIMEOUT", "subagent", 0.87, "Subagent task timed out before completion.", [_evidence(subagent_timeout)], "Inspect subagent prompt complexity, timeout settings, and delegated tool behavior.")

    subagent_error = _find(timeline, lambda item: item.get("phase") == "subagent" and item.get("status") == "error")
    if subagent_error is not None:
        return _result("SUBAGENT_ERROR", "subagent", 0.82, "Subagent failed during delegated task execution.", [_evidence(subagent_error)], "Inspect the subagent event and parent task tool call.")

    tool_error = _find(timeline, lambda item: item.get("phase") == "tool" and item.get("status") == "error")
    if tool_error is not None:
        return _result("TOOL_ERROR", "tool", 0.8, "Tool execution failed during the run.", [_evidence(tool_error)], "Inspect tool arguments, sandbox path mapping, and tool output.")

    model_error = _find(timeline, lambda item: item.get("phase") == "model" and item.get("status") == "error")
    if model_error is not None:
        return _result("MODEL_ERROR", "model", 0.78, "Model invocation failed or returned an error fallback.", [_evidence(model_error)], "Inspect provider configuration, model availability, and request payload.")

    if status == "error":
        return _result(
            "UNKNOWN_RUNTIME_ERROR",
            "runtime",
            0.4,
            "Run failed without a more specific diagnostic signal.",
            [{"seq": None, "event_type": "run.error", "summary": error or "unknown runtime error"}],
            "Inspect raw run events and server logs for this run_id.",
        )

    return _result("NONE", "runtime", 0.8, "No failure was detected.", [], "No action required.")
