"""Cryptographic helpers: Argon2id passwords, JWTs, Fernet encryption, HMAC validation."""

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def generate_secure_token(nbytes: int = 32) -> str:
    """Generate a URL-safe high-entropy random token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    """Deterministically hash opaque tokens (refresh/reset/invite) using SHA-256."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str | UUID,
    organization_id: str | UUID | None = None,
    role: str | None = None,
    is_superadmin: bool = False,
    session_id: str | UUID | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token."""
    settings = get_settings()
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": secrets.token_hex(16),
        "is_superadmin": is_superadmin,
    }
    if organization_id is not None:
        payload["org_id"] = str(organization_id)
    if role is not None:
        payload["role"] = role
    if session_id is not None:
        payload["sid"] = str(session_id)

    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    payload: dict[str, Any] = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def _get_fernet() -> Fernet:
    """Resolve Fernet instance from ENCRYPTION_KEY, deriving deterministically in dev if unset."""
    settings = get_settings()
    raw_key = settings.encryption_key.strip()
    if raw_key:
        return Fernet(raw_key.encode("utf-8"))
    if settings.environment == "production":
        raise RuntimeError("ENCRYPTION_KEY must be explicitly configured in production")
    derived = base64.urlsafe_b64encode(hashlib.sha256(settings.secret_key.encode("utf-8")).digest())
    return Fernet(derived)


def encrypt_secret(plaintext: str) -> str:
    """Encrypt sensitive integration credentials at rest."""
    if not plaintext:
        return ""
    fernet = _get_fernet()
    return fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt integration credentials encrypted with encrypt_secret."""
    if not ciphertext:
        return ""
    fernet = _get_fernet()
    try:
        return fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt integration credential") from exc


def verify_hmac_sha256(raw_body: bytes, signature_header: str | None, secret: str) -> bool:
    """Verify Meta X-Hub-Signature-256 header using constant-time comparison."""
    if not signature_header or not secret:
        return False
    if not signature_header.startswith("sha256="):
        return False
    provided_sig = signature_header[len("sha256=") :].strip().lower()
    expected_sig = (
        hmac.new(
            secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        )
        .hexdigest()
        .lower()
    )
    return hmac.compare_digest(provided_sig, expected_sig)


def constant_time_equals(a: str, b: str) -> bool:
    """Constant-time string comparison for webhook verify tokens."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
