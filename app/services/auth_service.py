from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    get_password_hash,
    utc_now,
    verify_password,
    decode_token,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.schemas.auth import TokenResponse


class AuthServiceError(Exception):
    def __init__(self, detail: str, status_code: int):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def register_candidate(db: Session, *, email: str, password: str) -> User:
    return _create_user(db, email=email, password=password, role=UserRole.candidate)


def create_admissions_user(db: Session, *, email: str, password: str) -> User:
    return _create_user(db, email=email, password=password, role=UserRole.admissions)


def login_user(db: Session, *, email: str, password: str) -> TokenResponse:
    user = get_user_by_email(db, email=email)
    if user is None or not verify_password(password, user.password_hash):
        raise AuthServiceError("Invalid email or password.", 401)

    return issue_tokens(db, user=user)


def refresh_user_tokens(db: Session, *, refresh_token: str) -> TokenResponse:
    payload = _decode_refresh_token(refresh_token)
    user = _get_user_from_payload(db, payload)
    stored_token = _get_refresh_token(db, user_id=user.id, jti=_get_jti_from_payload(payload))
    if stored_token is None or stored_token.revoked_at is not None:
        raise AuthServiceError("Refresh token is invalid or revoked.", 401)

    if stored_token.expires_at <= utc_now():
        raise AuthServiceError("Refresh token has expired.", 401)

    stored_token.revoked_at = utc_now()
    token_response = _issue_tokens_without_commit(db, user=user)
    db.commit()
    return token_response


def logout_user(db: Session, *, refresh_token: str) -> None:
    payload = _decode_refresh_token(refresh_token)
    user = _get_user_from_payload(db, payload)
    stored_token = _get_refresh_token(db, user_id=user.id, jti=_get_jti_from_payload(payload))
    if stored_token is None:
        raise AuthServiceError("Refresh token is invalid.", 401)

    if stored_token.revoked_at is None:
        stored_token.revoked_at = utc_now()
        db.commit()


def get_current_user_from_token(db: Session, *, access_token: str) -> User:
    try:
        payload = decode_token(access_token, expected_type="access")
    except TokenError as exc:
        raise AuthServiceError(exc.detail, 401) from exc

    user = _get_user_from_payload(db, payload)
    if payload.get("role") != user.role.value:
        raise AuthServiceError("Token role does not match the current user role.", 401)

    return user


def issue_tokens(db: Session, *, user: User) -> TokenResponse:
    token_response = _issue_tokens_without_commit(db, user=user)
    db.commit()
    return token_response


def get_user_by_email(db: Session, *, email: str) -> User | None:
    normalized_email = _normalize_email(email)
    statement = select(User).where(User.email == normalized_email)
    return db.scalar(statement)


def _create_user(db: Session, *, email: str, password: str, role: UserRole) -> User:
    user = User(
        email=_normalize_email(email),
        password_hash=get_password_hash(password),
        role=role,
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AuthServiceError("User with this email already exists.", 409) from exc

    db.refresh(user)
    return user


def _issue_tokens_without_commit(db: Session, *, user: User) -> TokenResponse:
    access_token, _, _ = create_access_token(user_id=user.id, role=user.role)
    refresh_token, jti, expires_at = create_refresh_token(user_id=user.id, role=user.role)
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=jti,
            expires_at=expires_at,
        )
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


def _decode_refresh_token(refresh_token: str) -> dict[str, str]:
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise AuthServiceError(exc.detail, 401) from exc
    return payload


def _get_user_from_payload(db: Session, payload: dict[str, str]) -> User:
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdigit():
        raise AuthServiceError("Token subject is invalid.", 401)

    user = db.get(User, int(subject))
    if user is None:
        raise AuthServiceError("User was not found.", 401)

    return user


def _get_refresh_token(db: Session, *, user_id: int, jti: str) -> RefreshToken | None:
    statement = select(RefreshToken).where(
        RefreshToken.user_id == user_id,
        RefreshToken.jti == jti,
    )
    return db.scalar(statement)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _get_jti_from_payload(payload: dict[str, str]) -> str:
    jti = payload.get("jti")
    if not isinstance(jti, str) or not jti:
        raise AuthServiceError("Token ID is invalid.", 401)

    return jti
