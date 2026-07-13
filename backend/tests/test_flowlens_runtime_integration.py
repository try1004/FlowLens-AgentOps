"""Runtime event fixtures exercise the complete FlowLens diagnostics pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from deerflow.runtime.diagnostics.service import build_diagnostics_response
from deerflow.runtime.events.store.memory import MemoryRunEventStore

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "flowlens"
FIXTURE_NAMES = (
    "tool_error",
    "subagent_timeout",
    "mcp_auth_error",
    "memory_update_error",
    "rollback",
    "success",
)
FORBIDDEN_VALUES = ("access-token-value", "sk-test", "private memory", "private conversation")
EXPECTED_TIMELINE_STATUS = {
    "queued": "pending",
    "running": "running",
    "success": "success",
    "error": "error",
    "skipped": "skipped",
}


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.anyio
@pytest.mark.parametrize("fixture_name", FIXTURE_NAMES)
async def test_runtime_evidence_builds_expected_primary_cause(fixture_name: str):
    fixture = _load_fixture(fixture_name)
    store = MemoryRunEventStore()
    thread_id = f"thread-{fixture_name}"
    run_id = f"run-{fixture_name}"

    for event in fixture["events"]:
        await store.put(thread_id=thread_id, run_id=run_id, **event)

    events = await store.list_events(thread_id, run_id, limit=5000)
    record_data = fixture["record"]
    record = SimpleNamespace(
        run_id=run_id,
        thread_id=thread_id,
        status=SimpleNamespace(value=record_data["status"]),
        error=record_data["error"],
        abort_action=record_data["abort_action"],
    )

    response = build_diagnostics_response(record, events, limit=5000)

    assert response["failure_attribution"]["primary_cause"] == fixture["expected_primary_cause"]
    assert response["data_completeness"] == "complete"
    assert len(response["timeline"]) == len(fixture["events"])
    assert [item["status"] for item in response["timeline"]] == [
        EXPECTED_TIMELINE_STATUS[event["metadata"]["status"]] for event in fixture["events"]
    ]
    assert not any(value in json.dumps(response).casefold() for value in FORBIDDEN_VALUES)


def test_runtime_fixtures_contain_correlated_privacy_safe_metadata():
    for fixture_name in FIXTURE_NAMES:
        fixture = _load_fixture(fixture_name)
        rendered = json.dumps(fixture).casefold()
        assert not any(value in rendered for value in FORBIDDEN_VALUES)
        for event in fixture["events"]:
            metadata = event["metadata"]
            assert metadata["component"]
            assert metadata["status"]
            assert metadata.get("span_id")
