"""RS256 platform tokens used by DeerFlow Runtime and FlowLens MCP."""

from __future__ import annotations

import base64
import os
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from pydantic import BaseModel, ValidationError, field_validator

PLATFORM_ALGORITHM = "RS256"
TOOLS_DISCOVERY_SCOPE = "agentops.tools.discover"
AGENTOPS_READ_SCOPES: tuple[str, ...] = (
    "agentops.health.read",
    "agentops.runs.read",
    "agentops.timeline.read",
    "agentops.diagnostics.read",
    "agentops.runs.compare",
)
SQLITE_ANALYTICS_READ_SCOPES: tuple[str, ...] = (
    "analytics.schema.read",
    "analytics.query.read",
)
_TRUTHY_VALUES = frozenset({"1", "true", "yes", "on"})


class PlatformTokenError(ValueError):
    """Raised when platform token configuration or validation fails."""


@dataclass(frozen=True, slots=True)
class PlatformTokenSettings:
    """Key material and claim policy for FlowLens platform tokens."""

    private_key_pem: str | None = field(repr=False)
    public_key_pem: str = field(repr=False)
    kid: str
    issuer: str
    audience: str
    client_id: str
    client_secret: str = field(repr=False)
    token_ttl_seconds: int = 300

    @classmethod
    def from_env(
        cls,
        *,
        require_private_key: bool = True,
    ) -> PlatformTokenSettings:
        """Load platform token settings from environment-backed PEM files."""
        private_path = os.getenv("FLOWLENS_MCP_JWT_PRIVATE_KEY_PATH", "").strip()
        public_path = os.getenv("FLOWLENS_MCP_JWT_PUBLIC_KEY_PATH", "").strip()
        client_secret = os.getenv("FLOWLENS_MCP_CLIENT_SECRET", "")

        if not public_path:
            raise PlatformTokenError(
                "FLOWLENS_MCP_JWT_PUBLIC_KEY_PATH is required",
            )
        if require_private_key and not private_path:
            raise PlatformTokenError(
                "FLOWLENS_MCP_JWT_PRIVATE_KEY_PATH is required",
            )
        if not client_secret:
            raise PlatformTokenError("FLOWLENS_MCP_CLIENT_SECRET is required")

        try:
            ttl_seconds = int(
                os.getenv("FLOWLENS_MCP_TOKEN_TTL_SECONDS", "300"),
            )
        except ValueError as exc:
            raise PlatformTokenError(
                "FLOWLENS_MCP_TOKEN_TTL_SECONDS must be an integer",
            ) from exc
        if ttl_seconds <= 0:
            raise PlatformTokenError(
                "FLOWLENS_MCP_TOKEN_TTL_SECONDS must be positive",
            )

        return cls(
            private_key_pem=(_read_key_file(private_path) if private_path else None),
            public_key_pem=_read_key_file(public_path),
            kid=os.getenv(
                "FLOWLENS_MCP_JWT_KID",
                "flowlens-local-1",
            ).strip()
            or "flowlens-local-1",
            issuer=os.getenv(
                "FLOWLENS_MCP_ISSUER",
                "deerflow-gateway",
            ).strip()
            or "deerflow-gateway",
            audience=os.getenv(
                "FLOWLENS_MCP_AUDIENCE",
                "flowlens-platform",
            ).strip()
            or "flowlens-platform",
            client_id=os.getenv(
                "FLOWLENS_MCP_CLIENT_ID",
                "deerflow-runtime",
            ).strip()
            or "deerflow-runtime",
            client_secret=client_secret,
            token_ttl_seconds=ttl_seconds,
        )


class PlatformTokenClaims(BaseModel):
    """Validated immutable identity and authorization claims."""

    model_config = {"frozen": True}

    iss: str
    sub: str
    tenant_id: str
    aud: str | list[str]
    scope: list[str]
    origin_run_id: str | None = None
    azp: str
    jti: str
    iat: datetime
    exp: datetime
    ver: int

    @field_validator("scope")
    @classmethod
    def _require_unique_scopes(cls, value: list[str]) -> list[str]:
        if not value or any(not scope for scope in value):
            raise ValueError("scope must contain non-empty values")
        if len(value) != len(set(value)):
            raise ValueError("scope values must be unique")
        return value


class PlatformTokenIssuer:
    """Issue short-lived service and delegated platform tokens."""

    def __init__(self, settings: PlatformTokenSettings) -> None:
        if not settings.private_key_pem:
            raise PlatformTokenError(
                "Private key is required for token issuance",
            )
        self._settings = settings

    def issue_service_token(self) -> str:
        """Issue a least-privilege client token for MCP tool discovery."""
        return self._issue(
            subject=self._settings.client_id,
            tenant_id="system",
            scopes=[TOOLS_DISCOVERY_SCOPE],
            origin_run_id=None,
            token_version=0,
        )

    def issue_delegated_token(
        self,
        *,
        user_id: str,
        tenant_id: str,
        token_version: int,
        origin_run_id: str,
        scopes: tuple[str, ...] = AGENTOPS_READ_SCOPES,
    ) -> str:
        """Issue a user-bound token for read-only AgentOps inspection."""
        return self._issue(
            subject=user_id,
            tenant_id=tenant_id,
            scopes=list(scopes),
            origin_run_id=origin_run_id,
            token_version=token_version,
        )

    def _issue(
        self,
        *,
        subject: str,
        tenant_id: str,
        scopes: list[str],
        origin_run_id: str | None,
        token_version: int,
    ) -> str:
        now = datetime.now(UTC)
        payload = {
            "iss": self._settings.issuer,
            "sub": subject,
            "tenant_id": tenant_id,
            "aud": self._settings.audience,
            "scope": scopes,
            "origin_run_id": origin_run_id,
            "azp": self._settings.client_id,
            "jti": str(uuid.uuid4()),
            "iat": now,
            "exp": now + timedelta(seconds=self._settings.token_ttl_seconds),
            "ver": token_version,
        }
        return jwt.encode(
            payload,
            self._settings.private_key_pem,
            algorithm=PLATFORM_ALGORITHM,
            headers={"kid": self._settings.kid},
        )


def ensure_platform_tokens_configured_if_enabled() -> PlatformTokenSettings | None:
    """Validate key material at startup when FlowLens MCP is enabled."""
    enabled = os.getenv("FLOWLENS_MCP_ENABLED", "").strip().lower() in _TRUTHY_VALUES
    if not enabled:
        return None
    return PlatformTokenSettings.from_env()


def verify_platform_token(
    token: str,
    settings: PlatformTokenSettings | None = None,
) -> PlatformTokenClaims:
    """Verify signature, key id, issuer, audience, time, and claims."""
    resolved_settings = settings or PlatformTokenSettings.from_env(
        require_private_key=False,
    )
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != PLATFORM_ALGORITHM:
            raise PlatformTokenError("Unsupported platform token algorithm")
        if header.get("kid") != resolved_settings.kid:
            raise PlatformTokenError("Unknown platform token key id")

        payload = jwt.decode(
            token,
            resolved_settings.public_key_pem,
            algorithms=[PLATFORM_ALGORITHM],
            audience=resolved_settings.audience,
            issuer=resolved_settings.issuer,
            options={
                "require": [
                    "iss",
                    "sub",
                    "tenant_id",
                    "aud",
                    "scope",
                    "azp",
                    "jti",
                    "iat",
                    "exp",
                    "ver",
                ],
            },
        )
        claims = PlatformTokenClaims.model_validate(payload)
        if claims.azp != resolved_settings.client_id:
            raise PlatformTokenError(
                "Untrusted platform token authorized party",
            )
        return claims
    except PlatformTokenError:
        raise
    except (jwt.PyJWTError, ValidationError, TypeError, ValueError) as exc:
        raise PlatformTokenError("Invalid platform token") from exc


def build_platform_jwks(
    settings: PlatformTokenSettings | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Return the public key as an RFC 7517 JSON Web Key Set."""
    resolved_settings = settings or PlatformTokenSettings.from_env(
        require_private_key=False,
    )
    try:
        public_key = serialization.load_pem_public_key(
            resolved_settings.public_key_pem.encode(),
        )
    except (TypeError, ValueError) as exc:
        raise PlatformTokenError("Invalid RSA public key") from exc
    if not isinstance(public_key, RSAPublicKey):
        raise PlatformTokenError("Platform public key must be RSA")

    numbers = public_key.public_numbers()
    return {
        "keys": [
            {
                "kty": "RSA",
                "use": "sig",
                "alg": PLATFORM_ALGORITHM,
                "kid": resolved_settings.kid,
                "n": _base64url_uint(numbers.n),
                "e": _base64url_uint(numbers.e),
            }
        ]
    }


def _read_key_file(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise PlatformTokenError(
            f"Unable to read platform key file: {path}",
        ) from exc


def _base64url_uint(value: int) -> str:
    length = max(1, (value.bit_length() + 7) // 8)
    encoded = base64.urlsafe_b64encode(
        value.to_bytes(length, "big"),
    )
    return encoded.rstrip(b"=").decode("ascii")
