"""Generate local-only FlowLens MCP RSA key material for Docker development."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def generate(directory: Path) -> None:
    """Create a key pair only when it is absent, preserving existing sessions."""

    private_path = directory / "private.pem"
    public_path = directory / "public.pem"
    if private_path.exists() and public_path.exists():
        return

    directory.mkdir(parents=True, exist_ok=True)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ),
    )
    public_path.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ),
    )
    os.chmod(private_path, 0o600)
    os.chmod(public_path, 0o644)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    generate(args.directory)


if __name__ == "__main__":
    main()
