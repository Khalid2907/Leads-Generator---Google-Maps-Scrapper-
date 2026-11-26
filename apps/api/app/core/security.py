"""Password hashing (Argon2id), JWT access tokens, and opaque token hashing."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings, get_settings
from app.core.errors import UnauthorizedError

_password_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    subject: str
    workspace_id: str | None
    role: str | None
    issued_at: datetime
    expires_at: datetime
    jti: str


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password with Argon2id."""
    if not plain_password:
        raise ValueError("Password must not be empty")
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Constant-time Argon2id verification."""
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically random URL-safe token (refresh / API / invitation)."""
    return secrets.token_urlsafe(nbytes)


def hash_opaque_token(token: str) -> str:
    """SHA-256 hex digest for storing refresh/API/invitation tokens at rest."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str | uuid.UUID,
    *,
    workspace_id: str | uuid.UUID | None = None,
    role: str | None = None,
    expires_delta: timedelta | None = None,
    settings: Settings | None = None,
) -> str:
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=cfg.access_token_expire_minutes))
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    if workspace_id is not None:
        payload["wid"] = str(workspace_id)
    if role is not None:
        payload["role"] = role
    return jwt.encode(
        payload,
        cfg.jwt_secret_key.get_secret_value(),
        algorithm=cfg.jwt_algorithm,
    )


def decode_access_token(token: str, *, settings: Settings | None = None) -> AccessTokenClaims:
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            cfg.jwt_secret_key.get_secret_value(),
            algorithms=[cfg.jwt_algorithm],
            options={"require": ["sub", "iat", "exp", "jti"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Access token has expired", code="token_expired") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid access token", code="invalid_token") from exc

    return AccessTokenClaims(
        subject=str(payload["sub"]),
        workspace_id=str(payload["wid"]) if payload.get("wid") is not None else None,
        role=str(payload["role"]) if payload.get("role") is not None else None,
        issued_at=datetime.fromtimestamp(int(payload["iat"]), tz=UTC),
        expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
        jti=str(payload["jti"]),
    )
