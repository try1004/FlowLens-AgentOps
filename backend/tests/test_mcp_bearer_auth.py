"""Bearer authentication tests for FlowLens platform tokens."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Request
from starlette.testclient import TestClient

from app.gateway.auth.models import User
from app.gateway.auth.platform_tokens import (
    PlatformTokenIssuer,
    PlatformTokenSettings,
)
from app.gateway.auth_middleware import AuthMiddleware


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
    def __init__(self, user: User | None) -> None:
        self._user = user

    async def get_user(self, user_id: str) -> User | None:
        if self._user is None or str(self._user.id) != user_id:
            return None
        return self._user


def _make_client(
    monkeypatch,
    *,
    settings: PlatformTokenSettings,
    user: User,
) -> TestClient:
    from app.gateway import deps

    monkeypatch.setattr(
        PlatformTokenSettings,
        "from_env",
        classmethod(lambda cls, **kwargs: settings),
    )
    monkeypatch.setattr(
        deps,
        "get_local_provider",
        lambda: _FakeProvider(user),
    )

    app = FastAPI()
    app.add_middleware(AuthMiddleware)

    @app.get("/api/agentops/runs")
    async def list_runs(request: Request):
        return {
            "user_id": await deps.get_current_user(request),
            "permissions": request.state.auth.permissions,
            "platform_scopes": sorted(request.state.platform_scopes),
        }

    return TestClient(app)


def _delegated_token(
    settings: PlatformTokenSettings,
    user: User,
    *,
    token_version: int | None = None,
    tenant_id: str | None = None,
) -> str:
    return PlatformTokenIssuer(settings).issue_delegated_token(
        user_id=str(user.id),
        tenant_id=tenant_id or user.tenant_id,
        token_version=(
            user.token_version
            if token_version is None
            else token_version
        ),
        origin_run_id="origin-run",
    )


def test_gateway_accepts_platform_bearer_and_maps_read_permission(
    monkeypatch,
    rsa_settings,
):
    user = User(
        id=uuid4(),
        email="user-a@example.com",
        tenant_id="tenant-a",
        token_version=3,
    )
    client = _make_client(
        monkeypatch,
        settings=rsa_settings,
        user=user,
    )
    token = _delegated_token(rsa_settings, user)

    response = client.get(
        "/api/agentops/runs",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["user_id"] == str(user.id)
    assert "runs:read" in response.json()["permissions"]
    assert "agentops.timeline.read" in response.json()["platform_scopes"]


def test_gateway_rejects_wrong_audience_bearer(
    monkeypatch,
    rsa_settings,
):
    user = User(
        id=uuid4(),
        email="user-a@example.com",
        tenant_id="tenant-a",
    )
    client = _make_client(
        monkeypatch,
        settings=rsa_settings,
        user=user,
    )
    wrong_audience_settings = replace(
        rsa_settings,
        audience="wrong-platform",
    )
    token = _delegated_token(wrong_audience_settings, user)

    response = client.get(
        "/api/agentops/runs",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("token_version", "tenant_id"),
    [
        (2, "tenant-a"),
        (3, "tenant-b"),
    ],
)
def test_gateway_rejects_stale_or_cross_tenant_bearer(
    monkeypatch,
    rsa_settings,
    token_version,
    tenant_id,
):
    user = User(
        id=uuid4(),
        email="user-a@example.com",
        tenant_id="tenant-a",
        token_version=3,
    )
    client = _make_client(
        monkeypatch,
        settings=rsa_settings,
        user=user,
    )
    token = _delegated_token(
        rsa_settings,
        user,
        token_version=token_version,
        tenant_id=tenant_id,
    )

    response = client.get(
        "/api/agentops/runs",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
