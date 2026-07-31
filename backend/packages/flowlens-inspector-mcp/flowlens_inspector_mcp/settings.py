"""Environment-backed settings for the FlowLens Inspector MCP service."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InspectorSettings:
    """Network configuration only; identity comes from each MCP request."""

    gateway_url: str
    host: str
    port: int
    issuer_url: str
    resource_url: str

    @classmethod
    def from_env(cls) -> InspectorSettings:
        return cls(
            gateway_url=os.getenv(
                "FLOWLENS_INSPECTOR_GATEWAY_URL",
                "http://gateway:8000",
            ).rstrip("/"),
            host=os.getenv("FLOWLENS_INSPECTOR_HOST", "0.0.0.0"),
            port=int(os.getenv("FLOWLENS_INSPECTOR_PORT", "8012")),
            issuer_url=os.getenv(
                "FLOWLENS_INSPECTOR_ISSUER_URL",
                "http://gateway:8000",
            ).rstrip("/"),
            resource_url=os.getenv(
                "FLOWLENS_INSPECTOR_RESOURCE_URL",
                "http://flowlens-inspector:8012",
            ).rstrip("/"),
        )
