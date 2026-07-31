"""Structured, auditable fallback reporting for AgentOps diagnostics."""

from __future__ import annotations

from langchain.tools import tool

from deerflow.runtime.diagnostics.emitter import find_diagnostic_recorder
from deerflow.tools.types import Runtime


@tool("report_fallback", parse_docstring=True)
def report_fallback(
    runtime: Runtime,
    failed_component: str,
    fallback_component: str,
    constraint_satisfied: bool,
    result_verified: bool,
    verification: str,
    reason: str,
) -> str:
    """Declare a verified fallback after a tool or MCP operation failed.

    Call this only after the replacement component has completed successfully.
    Set constraint_satisfied to false when the user required the original tool,
    source, freshness, or write guarantee. Set result_verified to true only
    when verification is concrete and describe that check in verification.

    Args:
        failed_component: Exact failed component shown in the execution trace.
        fallback_component: Exact replacement component that completed successfully.
        constraint_satisfied: Whether the fallback still meets the user's explicit constraints.
        result_verified: Whether the fallback result was concretely verified.
        verification: Privacy-safe description of the verification performed.
        reason: Privacy-safe reason the original component was replaced.
    """

    failed_component = failed_component.strip()
    fallback_component = fallback_component.strip()
    verification = verification.strip()
    reason = reason.strip()
    if not failed_component or not fallback_component or not verification or not reason:
        return "Fallback declaration rejected: component names, verification, and reason are required."

    recorder = find_diagnostic_recorder(runtime)
    if recorder is None:
        return "Fallback declaration could not be recorded because diagnostics are unavailable."

    recorder.record_diagnostic_event(
        "runtime.fallback.declared",
        component="fallback",
        status="success",
        content="Verified fallback declared.",
        metadata={
            "failed_component": failed_component,
            "fallback_component": fallback_component,
            "constraint_satisfied": constraint_satisfied,
            "result_verified": result_verified,
            "verification": verification,
            "reason": reason,
        },
    )
    return "Fallback declaration recorded for FlowLens diagnostics."
