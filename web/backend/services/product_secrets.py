"""Independent runtime credentials for each generated product."""
import hashlib
import hmac
import os
import secrets

from core.paths import secrets_dir
from security.signing_key_storage import load_or_create_private_bytes


def _validate(raw: bytes) -> bytes:
    if len(raw) != 32:
        raise ValueError("Invalid product credential root")
    return raw


def product_runtime_keys(product: str) -> dict[str, str]:
    override = os.environ.get("AIFACTORY_PRODUCT_JWT_SECRET", "").strip()
    if override:
        root = override.encode()
        if len(root) < 32:
            raise ValueError("Product credential root requires 32 or more bytes")
    else:
        root = load_or_create_private_bytes(
            secrets_dir() / "product-credential-root", lambda: secrets.token_bytes(32), _validate
        )

    def derive(purpose: str) -> str:
        context = f"aicom/product/v1\0{purpose}\0{product}".encode()
        return hmac.new(root, context, hashlib.sha256).hexdigest()

    signing = derive("jwt")
    return {"SECRET_KEY": signing, "JWT_SECRET": signing, "SESSION_SECRET": derive("session"),
            "POSTGRES_PASSWORD": derive("postgres"), "SANDBOX_DEMO_PASSWORD": derive("demo")}
