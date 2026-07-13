"""Redact credentials and sensitive memory content from diagnostics."""

from __future__ import annotations

import re
from typing import Any

_SENSITIVE_KEYS = {
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "client_secret",
    "password",
    "secret",
    "memory_text",
    "memory_content",
}
_REDACTED = "[REDACTED]"
_BEARER_PATTERN = re.compile(r"(?i)\bbearer\s+[a-z0-9._~+/=-]+")
_OPENAI_KEY_PATTERN = re.compile(r"\bsk-[a-zA-Z0-9_-]{8,}\b")


def _redact_string(value: str, max_string_length: int) -> str:
    redacted = _BEARER_PATTERN.sub(f"Bearer {_REDACTED}", value)
    redacted = _OPENAI_KEY_PATTERN.sub(_REDACTED, redacted)
    if len(redacted) > max_string_length:
        return f"{redacted[:max_string_length]}...[TRUNCATED]"
    return redacted


def redact_value(value: Any, *, max_string_length: int = 4000) -> Any:
    """Return a recursively redacted copy while preserving container shapes."""

    if isinstance(value, dict):
        return {
            key: _REDACTED
            if isinstance(key, str) and key.casefold() in _SENSITIVE_KEYS
            else redact_value(item, max_string_length=max_string_length)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_value(item, max_string_length=max_string_length) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_value(item, max_string_length=max_string_length) for item in value)
    if isinstance(value, str):
        return _redact_string(value, max_string_length)
    return value


def redact_event(event: dict[str, Any]) -> dict[str, Any]:
    """Return one event with sensitive nested values removed."""

    return redact_value(event)
