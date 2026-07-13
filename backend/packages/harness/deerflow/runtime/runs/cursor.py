"""Opaque cursor helpers for user-scoped run pagination."""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import datetime


class InvalidRunCursor(ValueError):
    """Raised when a run-list cursor is malformed or incomplete."""


@dataclass(frozen=True, slots=True)
class RunCursor:
    created_at: str
    run_id: str


def encode_run_cursor(created_at: str, run_id: str) -> str:
    payload = json.dumps(
        {"created_at": created_at, "run_id": run_id},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_run_cursor(value: str) -> RunCursor:
    try:
        padded = value + "=" * (-len(value) % 4)
        payload = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
        created_at = payload["created_at"]
        run_id = payload["run_id"]
        if not isinstance(created_at, str) or not isinstance(run_id, str) or not created_at or not run_id:
            raise InvalidRunCursor("Cursor fields must be non-empty strings")
        datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, InvalidRunCursor):
            raise
        raise InvalidRunCursor("Malformed run cursor") from exc
    return RunCursor(created_at=created_at, run_id=run_id)
