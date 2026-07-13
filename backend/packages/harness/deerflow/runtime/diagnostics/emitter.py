"""Runtime lookup contract for FlowLens diagnostic event recorders."""

from __future__ import annotations

from typing import Any, Protocol

from langchain_core.callbacks import BaseCallbackManager


class DiagnosticRecorder(Protocol):
    """Minimal recorder surface shared by instrumented runtime components."""

    def record_diagnostic_event(
        self,
        event_type: str,
        *,
        component: str,
        status: str,
        content: str | dict[str, Any] = "",
        span_id: str | None = None,
        parent_span_id: str | None = None,
        duration_ms: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None: ...

    def record_diagnostic_event_threadsafe(self, event_type: str, **kwargs: Any) -> None: ...


def find_diagnostic_recorder(runtime: Any) -> DiagnosticRecorder | None:
    """Return the first callback implementing the complete recorder protocol."""

    if runtime is None:
        return None
    config = getattr(runtime, "config", None)
    if not isinstance(config, dict):
        return None
    callbacks = config.get("callbacks")
    if isinstance(callbacks, BaseCallbackManager):
        callbacks = callbacks.handlers
    if not isinstance(callbacks, (list, tuple)):
        return None
    for callback in callbacks:
        if callable(getattr(callback, "record_diagnostic_event", None)) and callable(
            getattr(callback, "record_diagnostic_event_threadsafe", None)
        ):
            return callback
    return None
