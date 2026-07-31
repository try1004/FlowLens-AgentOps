"""HTTP contract tests for FlowLens token issuance and JWKS."""

from __future__ import annotations

import importlib
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from starlette.testclient import TestClient

from app.gateway.auth.models import User
from app.gateway.auth.platform_tokens import (
    PlatformTokenSettings,
    verify_platform_token,
)
from app.gateway.auth_middleware import AuthMiddleware
from app.gateway.csrf_middleware import CSRFMiddleware


@pytest.fixture
def rsa_settings():
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    return PlatformTokenSettings(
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
        token_ttl_seconds=300,
    )


class _FakeProvider:
    def __init__(self, user: User) -> None:
        self._user = user

    async def get_user(self, user_id: str) -> User | None:
        if str(self._user.id) == user_id:
            return self._user
        return None


def _make_client(
    monkeypatch,
    *,
    settings: PlatformTokenSettings,
    user: User,
) -> TestClient:
    token_router = importlib.import_module(
        "app.gateway.routers.mcp_tokens",
    )
    monkeypatch.setattr(
        PlatformTokenSettings,
        "from_env",
        classmethod(lambda cls, **kwargs: settings),
    )
    monkeypatch.setattr(
        token_router,
        "get_local_provider",
        lambda: _FakeProvider(user),
    )

    app = FastAPI()
    app.add_middleware(AuthMiddleware)
    app.add_middleware(CSRFMiddleware)
    app.include_router(token_router.router)
    return TestClient(app)


def test_client_credentials_issues_discovery_only_token(
    monkeypatch,
    rsa_settings,
):
    user = User(email="user-a@example.com")
    client = _make_client(
        monkeypatch,
        settings=rsa_settings,
        user=user,
    )

    response = client.post(
        "/api/v1/auth/mcp/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "deerflow-runtime",
            "client_secret": "test-client-secret",
        },
    )

    assert response.status_code == 200
    claims = verify_platform_token(
        response.json()["access_token"],
        rsa_settings,
    )
    assert claims.scope == ["agentops.tools.discover"]
    assert response.json()["token_type"] == "Bearer"
    assert response.json()["expires_in"] == 300


def test_runtime_delegation_derives_tenant_and_version_from_user(
    monkeypatch,
    rsa_settings,
):
    user = User(
        id=uuid4(),
        email="user-a@example.com",
        tenant_id="tenant-a",
        token_version=7,
    )
    client = _make_client(
        monkeypatch,
        settings=rsa_settings,
        user=user,
    )

    response = client.post(
        "/api/v1/auth/mcp/token",
        data={
            "grant_type": ("urn:deerflow:params:oauth:grant-type:runtime-delegation"),
            "client_id": "deerflow-runtime",
            "client_secret": "test-client-secret",
            "subject_user_id": str(user.id),
            "origin_run_id": "origin-run",
        },
    )

    assert response.status_code == 200
    claims = verify_platform_token(
        response.json()["access_token"],
        rsa_settings,
    )
    assert claims.sub == str(user.id)
    assert claims.tenant_id == "tenant-a"
    assert claims.ver == 7
    assert claims.origin_run_id == "origin-run"
    assert "agentops.diagnostics.read" in claims.scope


def test_runtime_delegation_can_issue_sqlite_read_scopes(
    monkeypatch,
    rsa_settings,
):
    user = User(id=uuid4(), email="user-a@example.com", tenant_id="tenant-a")
    client = _make_client(monkeypatch, settings=rsa_settings, user=user)

    response = client.post(
        "/api/v1/auth/mcp/token",
        data={
            "grant_type": "urn:deerflow:params:oauth:grant-type:runtime-delegation",
            "client_id": "deerflow-runtime",
            "client_secret": "test-client-secret",
            "subject_user_id": str(user.id),
            "origin_run_id": "origin-run",
            "resource": "sqlite-analytics",
        },
    )

    assert response.status_code == 200
    claims = verify_platform_token(response.json()["access_token"], rsa_settings)
    assert claims.scope == ["analytics.schema.read", "analytics.query.read"]


def test_token_endpoint_rejects_wrong_client_secret(
    monkeypatch,
    rsa_settings,
):
    client = _make_client(
        monkeypatch,
        settings=rsa_settings,
        user=User(email="user-a@example.com"),
    )

    response = client.post(
        "/api/v1/auth/mcp/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "deerflow-runtime",
            "client_secret": "wrong-secret",
        },
    )

    assert response.status_code == 401


def test_jwks_is_public_and_contains_configured_key(
    monkeypatch,
    rsa_settings,
):
    client = _make_client(
        monkeypatch,
        settings=rsa_settings,
        user=User(email="user-a@example.com"),
    )

    response = client.get("/.well-known/jwks.json")

    assert response.status_code == 200
    assert response.json()["keys"][0]["kid"] == "flowlens-test-key"
