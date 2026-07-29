"""Unit tests for FlowLens RS256 platform tokens."""

from __future__ import annotations

import importlib
from dataclasses import replace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def _token_module():
    return importlib.import_module("app.gateway.auth.platform_tokens")


@pytest.fixture
def rsa_settings():
    token_module = _token_module()
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return token_module.PlatformTokenSettings(
        private_key_pem=private_pem,
        public_key_pem=public_pem,
        kid="flowlens-test-key",
        issuer="deerflow-gateway",
        audience="flowlens-platform",
        client_id="deerflow-runtime",
        client_secret="test-client-secret",
        token_ttl_seconds=300,
    )


def test_delegated_token_contains_required_claims(rsa_settings):
    token_module = _token_module()
    token = token_module.PlatformTokenIssuer(
        rsa_settings,
    ).issue_delegated_token(
        user_id="user-a",
        tenant_id="tenant-a",
        token_version=3,
        origin_run_id="run-origin",
    )

    claims = token_module.verify_platform_token(token, rsa_settings)

    assert claims.sub == "user-a"
    assert claims.tenant_id == "tenant-a"
    assert claims.aud == "flowlens-platform"
    assert claims.origin_run_id == "run-origin"
    assert claims.azp == "deerflow-runtime"
    assert claims.ver == 3
    assert "agentops.timeline.read" in claims.scope


def test_service_token_is_limited_to_tool_discovery(rsa_settings):
    token_module = _token_module()
    token = token_module.PlatformTokenIssuer(
        rsa_settings,
    ).issue_service_token()

    claims = token_module.verify_platform_token(token, rsa_settings)

    assert claims.sub == "deerflow-runtime"
    assert claims.scope == ["agentops.tools.discover"]
    assert claims.origin_run_id is None


def test_verifier_rejects_wrong_audience(rsa_settings):
    token_module = _token_module()
    token = token_module.PlatformTokenIssuer(
        rsa_settings,
    ).issue_delegated_token(
        user_id="user-a",
        tenant_id="tenant-a",
        token_version=0,
        origin_run_id="run-origin",
    )
    wrong_audience = replace(
        rsa_settings,
        audience="another-platform",
    )

    with pytest.raises(token_module.PlatformTokenError):
        token_module.verify_platform_token(token, wrong_audience)


def test_verifier_rejects_wrong_authorized_party(rsa_settings):
    token_module = _token_module()
    wrong_client = replace(
        rsa_settings,
        client_id="untrusted-runtime",
    )
    token = token_module.PlatformTokenIssuer(
        wrong_client,
    ).issue_delegated_token(
        user_id="user-a",
        tenant_id="tenant-a",
        token_version=0,
        origin_run_id="run-origin",
    )

    with pytest.raises(token_module.PlatformTokenError):
        token_module.verify_platform_token(token, rsa_settings)


def test_jwks_exposes_only_the_public_rsa_key(rsa_settings):
    token_module = _token_module()

    jwks = token_module.build_platform_jwks(rsa_settings)

    assert len(jwks["keys"]) == 1
    key = jwks["keys"][0]
    assert key["kid"] == "flowlens-test-key"
    assert key["kty"] == "RSA"
    assert key["alg"] == "RS256"
    assert key["use"] == "sig"
    assert key["n"]
    assert key["e"]
    assert "private" not in str(jwks).lower()


def test_enabled_mcp_fails_fast_without_key_material(monkeypatch):
    token_module = _token_module()
    monkeypatch.setenv("FLOWLENS_MCP_ENABLED", "true")
    for name in (
        "FLOWLENS_MCP_JWT_PRIVATE_KEY_PATH",
        "FLOWLENS_MCP_JWT_PUBLIC_KEY_PATH",
        "FLOWLENS_MCP_CLIENT_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(token_module.PlatformTokenError):
        token_module.ensure_platform_tokens_configured_if_enabled()


def test_disabled_mcp_does_not_require_key_material(monkeypatch):
    token_module = _token_module()
    monkeypatch.setenv("FLOWLENS_MCP_ENABLED", "false")

    token_module.ensure_platform_tokens_configured_if_enabled()
