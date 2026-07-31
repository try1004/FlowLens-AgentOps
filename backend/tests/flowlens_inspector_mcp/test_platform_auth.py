"""Platform-token verification for the Inspector MCP boundary."""

from __future__ import annotations

import asyncio

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from flowlens_inspector_mcp.auth import PlatformTokenVerifier

from app.gateway.auth.platform_tokens import (
    PlatformTokenIssuer,
    PlatformTokenSettings,
)


def test_verifier_converts_a_valid_delegated_platform_token() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    settings = PlatformTokenSettings(
        private_key_pem=private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode(),
        public_key_pem=private_key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode(),
        kid="flowlens-test-key",
        issuer="deerflow-gateway",
        audience="flowlens-platform",
        client_id="deerflow-runtime",
        client_secret="test-client-secret",
    )
    token = PlatformTokenIssuer(settings).issue_delegated_token(
        user_id="user-a",
        tenant_id="tenant-a",
        token_version=2,
        origin_run_id="run-origin",
    )

    access_token = asyncio.run(PlatformTokenVerifier(settings).verify_token(token))

    assert access_token is not None
    assert access_token.client_id == "deerflow-runtime"
    assert "agentops.runs.read" in access_token.scopes


def test_verifier_rejects_malformed_tokens() -> None:
    assert asyncio.run(PlatformTokenVerifier().verify_token("not-a-jwt")) is None
