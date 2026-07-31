"""FastMCP adapter for DeerFlow's signed platform tokens."""

from __future__ import annotations

from mcp.server.auth.provider import AccessToken

from app.gateway.auth.platform_tokens import (
    PlatformTokenError,
    PlatformTokenSettings,
    verify_platform_token,
)


class PlatformTokenVerifier:
    """Verify a DeerFlow platform token at the Inspector MCP boundary."""

    def __init__(self, settings: PlatformTokenSettings | None = None) -> None:
        self._settings = settings

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            claims = verify_platform_token(token, self._settings)
        except PlatformTokenError:
            return None
        return AccessToken(
            token=token,
            client_id=claims.azp,
            scopes=claims.scope,
            expires_at=int(claims.exp.timestamp()),
        )
