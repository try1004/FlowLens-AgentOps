import importlib

import pytest


def _redaction_module():
    try:
        return importlib.import_module("deerflow.runtime.diagnostics.redaction")
    except ModuleNotFoundError:
        pytest.fail("FlowLens redaction module is not implemented")


def test_redact_event_masks_nested_credentials_and_memory_text():
    event = {
        "content": "Bearer secret-token",
        "metadata": {
            "headers": {"Authorization": "Bearer abc"},
            "api_key": "sk-test",
            "memory_text": "private profile",
            "safe": "visible",
        },
    }

    result = _redaction_module().redact_event(event)

    assert "secret-token" not in str(result)
    assert "sk-test" not in str(result)
    assert "private profile" not in str(result)
    assert result["metadata"]["safe"] == "visible"


def test_redact_value_masks_bearer_tokens_and_truncates_strings():
    result = _redaction_module().redact_value(
        "prefix Authorization: Bearer abc.def.ghi suffix " + "x" * 20,
        max_string_length=32,
    )

    assert "abc.def.ghi" not in result
    assert result.endswith("...[TRUNCATED]")


def test_redact_value_preserves_container_shapes():
    result = _redaction_module().redact_value(
        {"items": ["safe", {"password": "hidden"}], "pair": ("visible", "Bearer token")}
    )

    assert isinstance(result["items"], list)
    assert isinstance(result["pair"], tuple)
    assert result["items"][1]["password"] == "[REDACTED]"
    assert result["pair"][0] == "visible"
    assert "token" not in result["pair"][1]
