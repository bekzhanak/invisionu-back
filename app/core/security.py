from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from jwt import ExpiredSignatureError, InvalidTokenError

from app.core.config import settings
from app.models.user import UserRole

password_hasher = PasswordHasher()


class TokenError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def get_password_hash(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (InvalidHashError, VerifyMismatchError):
        return False


def create_access_token(*, user_id: int, role: UserRole) -> tuple[str, str, datetime]:
    return _create_token(
        user_id=user_id,
        role=role,
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(*, user_id: int, role: UserRole) -> tuple[str, str, datetime]:
    return _create_token(
        user_id=user_id,
        role=role,
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str, *, expected_type: str | None = None) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except ExpiredSignatureError as exc:
        raise TokenError("Token has expired.") from exc
    except InvalidTokenError as exc:
        raise TokenError("Token is invalid.") from exc

    if expected_type and payload.get("type") != expected_type:
        raise TokenError("Token type is invalid.")

    return payload


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _create_token(*, user_id: int, role: UserRole, token_type: str, expires_delta: timedelta) -> tuple[str, str, datetime]:
    issued_at = utc_now()
    expires_at = issued_at + expires_delta
    jti = str(uuid4())
    payload = {
        "sub": str(user_id),
        "role": role.value,
        "type": token_type,
        "jti": jti,
        "iat": issued_at,
        "exp": expires_at,
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at
