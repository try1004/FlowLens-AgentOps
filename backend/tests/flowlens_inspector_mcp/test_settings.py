"""Environment configuration for the Inspector MCP service."""

from __future__ import annotations

from flowlens_inspector_mcp.settings import InspectorSettings


def test_settings_use_container_safe_defaults(monkeypatch) -> None:
    monkeypatch.delenv("FLOWLENS_INSPECTOR_GATEWAY_URL", raising=False)
    monkeypatch.delenv("FLOWLENS_INSPECTOR_PORT", raising=False)

    settings = InspectorSettings.from_env()

    assert settings.gateway_url == "http://gateway:8000"
    assert settings.port == 8012


def test_settings_accept_explicit_public_resource_url(monkeypatch) -> None:
    monkeypatch.setenv("FLOWLENS_INSPECTOR_RESOURCE_URL", "http://localhost:8012")

    settings = InspectorSettings.from_env()

    assert settings.resource_url == "http://localhost:8012"
