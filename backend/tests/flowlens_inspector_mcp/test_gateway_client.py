"""Inspector Gateway client credential-boundary tests."""

from __future__ import annotations

from flowlens_inspector_mcp.gateway_client import GatewayClient


def test_gateway_client_uses_the_request_scoped_bearer_token() -> None:
    client = GatewayClient(
        "http://gateway:8000",
        token_provider=lambda: "delegated-user-token",
    )

    assert client.request_headers == {"Authorization": "Bearer delegated-user-token"}
