"""Failure attribution for FlowLens diagnostics."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .models import TimelinePhase


@dataclass(frozen=True, slots=True)
class CauseMatch:
    """One deterministic failure rule match."""

    category: str
    phase: TimelinePhase
    confidence: float
    root_cause: str
    evidence: list[dict[str, Any]]
    suggested_action: str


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
        "span_id": item.get("span_id"),
        "parent_span_id": item.get("parent_span_id"),
    }


def _find(timeline: list[dict[str, Any]], predicate) -> dict[str, Any] | None:
    return next((item for item in timeline if predicate(item)), None)


def _component_name(item: dict[str, Any]) -> str:
    """Return the normalized component identity used by fallback declarations."""

    component = str(item.get("component") or "").strip()
    if component and component not in {"mcp", "tool", "runtime"}:
        return component

    metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    if item.get("phase") == "mcp":
        server_name = str(metadata.get("server_name") or "mcp")
        tool_name = metadata.get("tool_name")
        return f"{server_name}.{tool_name}" if tool_name else server_name
    if item.get("phase") == "tool":
        return str(metadata.get("tool_name") or "tool")
    return component


def _has_verified_fallback(timeline: list[dict[str, Any]], error_index: int) -> bool:
    """Require an explicit declaration tied to a successful fallback tool."""

    error = timeline[error_index]
    failed_component = _component_name(error)
    for declaration_index, declaration in enumerate(timeline[error_index + 1 :], start=error_index + 1):
        if declaration.get("event_type") != "runtime.fallback.declared":
            continue
        metadata = declaration.get("metadata") if isinstance(declaration.get("metadata"), dict) else {}
        if metadata.get("failed_component") != failed_component:
            continue
        if metadata.get("constraint_satisfied") is not True or metadata.get("result_verified") is not True:
            continue
        fallback_component = str(metadata.get("fallback_component") or "").strip()
        verification = str(metadata.get("verification") or "").strip()
        if not fallback_component or not verification:
            continue
        if any(
            item.get("status") == "success" and _component_name(item) == fallback_component
            for item in timeline[error_index + 1 : declaration_index]
        ):
            return True
    return False


def _find_actionable_error(timeline: list[dict[str, Any]], predicate) -> dict[str, Any] | None:
    """Ignore retried errors and explicitly verified, constraint-safe fallbacks."""

    for index, item in enumerate(timeline):
        if not predicate(item):
            continue
        phase = item.get("phase")
        component = item.get("component")
        retried = any(
            later.get("phase") == phase
            and later.get("component") == component
            and later.get("status") == "success"
            for later in timeline[index + 1 :]
        )
        if not retried and not _has_verified_fallback(timeline, index):
            return item
    return None


def _contains(item: dict[str, Any], *needles: str) -> bool:
    haystack = " ".join(
        (
            str(item.get("event_type", "")),
            str(item.get("component", "")),
            str(item.get("summary", "")),
        )
    ).casefold()
    return any(needle.casefold() in haystack for needle in needles)


def _match(
    category: str,
    phase: TimelinePhase,
    confidence: float,
    root_cause: str,
    evidence: list[dict[str, Any]],
    suggested_action: str,
) -> CauseMatch:
    return CauseMatch(category, phase, confidence, root_cause, evidence, suggested_action)


def _response(matches: list[CauseMatch]) -> dict[str, Any]:
    primary = matches[0]
    result = asdict(primary)
    result.update(
        {
            "category": primary.category,
            "primary_cause": primary.category,
            "contributing_causes": [asdict(match) for match in matches[1:]],
        }
    )
    return result


def attribute_failure(record: Any | None, timeline: list[dict[str, Any]]) -> dict[str, Any]:
    """Classify primary and contributing causes using deterministic rules."""

    status = _status(record)
    matches: list[CauseMatch] = []
    abort_action = getattr(record, "abort_action", None) if record is not None else None
    error = str(getattr(record, "error", "") or "")

    if abort_action == "rollback" or "rolled back" in error.casefold():
        matches.append(
            _match(
                "CHECKPOINT_ROLLBACK",
                "runtime",
                0.95,
                "Run was cancelled with checkpoint rollback.",
                [{"seq": None, "event_type": "run.rollback", "summary": error or "rollback"}],
                "Inspect the pre-run checkpoint and the cancel action that requested rollback.",
            )
        )
    elif status == "interrupted":
        matches.append(
            _match(
                "USER_INTERRUPTED",
                "runtime",
                0.9,
                "Run was interrupted before normal completion.",
                [{"seq": None, "event_type": "run.interrupted", "summary": error or "interrupted"}],
                "Check whether the user stopped the run or the client connection cancelled execution.",
            )
        )

    guardrail = _find(
        timeline,
        lambda item: item.get("phase") == "middleware" and _contains(item, "guardrail"),
    )
    if guardrail is not None:
        matches.append(
            _match(
                "GUARDRAIL_DENIED",
                "middleware",
                0.9,
                "A guardrail policy denied a tool call.",
                [_evidence(guardrail)],
                "Review the guardrail policy and denied tool arguments.",
            )
        )

    loop = _find(timeline, lambda item: _contains(item, "loop"))
    if loop is not None:
        matches.append(
            _match(
                "LOOP_DETECTED",
                "middleware",
                0.88,
                "Loop detection stopped repeated Agent behavior.",
                [_evidence(loop)],
                "Inspect repeated tool calls and tighten prompt or tool-selection constraints.",
            )
        )

    mcp_auth = _find_actionable_error(
        timeline,
        lambda item: item.get("phase") == "mcp" and item.get("status") == "error" and _contains(item, "auth", "oauth", "unauthorized", "401"),
    )
    if mcp_auth is not None:
        matches.append(
            _match(
                "MCP_AUTH_ERROR",
                "mcp",
                0.92,
                "MCP authentication or token refresh failed.",
                [_evidence(mcp_auth)],
                "Verify MCP OAuth configuration and refresh-token permissions without exposing credentials.",
            )
        )

    mcp_session = _find_actionable_error(
        timeline,
        lambda item: item.get("phase") == "mcp" and item.get("status") == "error" and _contains(item, "session", "transport", "connect"),
    )
    if mcp_session is not None:
        matches.append(
            _match(
                "MCP_SESSION_ERROR",
                "mcp",
                0.87,
                "MCP session creation or transport failed.",
                [_evidence(mcp_session)],
                "Inspect MCP server reachability, transport settings, and session lifecycle.",
            )
        )

    memory_error = _find_actionable_error(
        timeline,
        lambda item: item.get("phase") == "memory" and item.get("status") == "error",
    )
    if memory_error is not None:
        matches.append(
            _match(
                "MEMORY_ERROR",
                "memory",
                0.86,
                "Memory injection or persistence failed.",
                [_evidence(memory_error)],
                "Inspect the memory operation metadata and storage availability; do not log memory content.",
            )
        )

    subagent_timeout = _find(
        timeline,
        lambda item: item.get("phase") == "subagent" and _contains(item, "timeout", "timed out"),
    )
    if subagent_timeout is not None:
        matches.append(
            _match(
                "SUBAGENT_TIMEOUT",
                "subagent",
                0.87,
                "Subagent task timed out before completion.",
                [_evidence(subagent_timeout)],
                "Inspect subagent prompt complexity, timeout settings, and delegated tool behavior.",
            )
        )
    else:
        subagent_error = _find_actionable_error(
            timeline,
            lambda item: item.get("phase") == "subagent" and item.get("status") == "error",
        )
        if subagent_error is not None:
            matches.append(
                _match(
                    "SUBAGENT_ERROR",
                    "subagent",
                    0.82,
                    "Subagent failed during delegated task execution.",
                    [_evidence(subagent_error)],
                    "Inspect the subagent event and parent task tool call.",
                )
            )

    tool_error = _find_actionable_error(
        timeline,
        lambda item: item.get("phase") == "tool" and item.get("status") == "error",
    )
    if tool_error is not None:
        matches.append(
            _match(
                "TOOL_ERROR",
                "tool",
                0.8,
                "Tool execution failed during the run.",
                [_evidence(tool_error)],
                "Inspect tool arguments, sandbox path mapping, and tool output.",
            )
        )

    mcp_tool_error = _find_actionable_error(
        timeline,
        lambda item: item.get("phase") == "mcp" and item.get("status") == "error" and _contains(item, "tool"),
    )
    if mcp_tool_error is not None:
        matches.append(
            _match(
                "MCP_TOOL_ERROR",
                "mcp",
                0.8,
                "MCP tool execution failed.",
                [_evidence(mcp_tool_error)],
                "Inspect the MCP tool arguments, server response, and parent tool span.",
            )
        )

    model_error = _find_actionable_error(
        timeline,
        lambda item: item.get("phase") == "model" and item.get("status") == "error",
    )
    if model_error is not None:
        matches.append(
            _match(
                "MODEL_ERROR",
                "model",
                0.78,
                "Model invocation failed or returned an error fallback.",
                [_evidence(model_error)],
                "Inspect provider configuration, model availability, and request payload.",
            )
        )

    if not matches and status == "error":
        matches.append(
            _match(
                "UNKNOWN_RUNTIME_ERROR",
                "runtime",
                0.4,
                "Run failed without a more specific diagnostic signal.",
                [{"seq": None, "event_type": "run.error", "summary": error or "unknown runtime error"}],
                "Inspect raw run events and server logs for this run_id.",
            )
        )

    if not matches:
        if status == "success":
            matches.append(_match("NONE", "runtime", 1.0, "Run completed successfully.", [], "No action required."))
        else:
            matches.append(_match("NONE", "runtime", 0.8, "No failure was detected.", [], "No action required."))
    return _response(matches)
