"""OAuth-style token and JWKS endpoints for FlowLens MCP."""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Form, HTTPException, status
from pydantic import BaseModel

from app.gateway.auth.platform_tokens import (
    AGENTOPS_READ_SCOPES,
    SQLITE_ANALYTICS_READ_SCOPES,
    TOOLS_DISCOVERY_SCOPE,
    PlatformTokenIssuer,
    PlatformTokenSettings,
    build_platform_jwks,
)
from app.gateway.deps import get_local_provider

RUNTIME_DELEGATION_GRANT = "urn:deerflow:params:oauth:grant-type:runtime-delegation"
_RESOURCE_SCOPES: dict[str, tuple[str, ...]] = {
    "flowlens-inspector": AGENTOPS_READ_SCOPES,
    "sqlite-analytics": SQLITE_ANALYTICS_READ_SCOPES,
}

router = APIRouter(tags=["mcp-auth"])


class PlatformTokenResponse(BaseModel):
    """OAuth-compatible bearer token response."""

    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    scope: str


def _authenticate_client(
    client_id: str,
    client_secret: str,
    settings: PlatformTokenSettings,
) -> None:
    valid_id = hmac.compare_digest(client_id, settings.client_id)
    valid_secret = hmac.compare_digest(
        client_secret,
        settings.client_secret,
    )
    if not (valid_id and valid_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid MCP client credentials",
            headers={"WWW-Authenticate": "Basic"},
        )


@router.get("/.well-known/jwks.json")
async def platform_jwks() -> dict:
    """Expose the current FlowLens platform verification key."""
    settings = PlatformTokenSettings.from_env(
        require_private_key=False,
    )
    return build_platform_jwks(settings)


@router.post(
    "/api/v1/auth/mcp/token",
    response_model=PlatformTokenResponse,
)
async def issue_mcp_token(
    grant_type: str = Form(...),
    client_id: str = Form(...),
    client_secret: str = Form(...),
    subject_user_id: str | None = Form(default=None),
    origin_run_id: str | None = Form(default=None),
    resource: str = Form(default="flowlens-inspector"),
) -> PlatformTokenResponse:
    """Issue least-privilege service or user-delegated MCP tokens."""
    settings = PlatformTokenSettings.from_env()
    _authenticate_client(client_id, client_secret, settings)
    issuer = PlatformTokenIssuer(settings)

    if grant_type == "client_credentials":
        return PlatformTokenResponse(
            access_token=issuer.issue_service_token(),
            expires_in=settings.token_ttl_seconds,
            scope=TOOLS_DISCOVERY_SCOPE,
        )

    if grant_type != RUNTIME_DELEGATION_GRANT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported grant_type",
        )
    if not subject_user_id or not origin_run_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=("subject_user_id and origin_run_id are required for runtime delegation"),
        )
    scopes = _RESOURCE_SCOPES.get(resource)
    if scopes is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported MCP resource",
        )

    user = await get_local_provider().get_user(subject_user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid delegation subject",
        )

    return PlatformTokenResponse(
        access_token=issuer.issue_delegated_token(
            user_id=str(user.id),
            tenant_id=user.tenant_id,
            token_version=user.token_version,
            origin_run_id=origin_run_id,
            scopes=scopes,
        ),
        expires_in=settings.token_ttl_seconds,
        scope=" ".join(scopes),
    )
