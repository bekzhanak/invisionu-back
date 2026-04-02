from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import CurrentUserResponse, LoginRequest, LogoutRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.services.auth_service import (
    AuthServiceError,
    issue_tokens,
    login_user,
    logout_user,
    refresh_user_tokens,
    register_candidate,
)

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    try:
        user = register_candidate(db, email=payload.email, password=payload.password)
        return issue_tokens(db, user=user)
    except AuthServiceError as exc:
        raise _to_http_exception(exc) from exc


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        return login_user(db, email=payload.email, password=payload.password)
    except AuthServiceError as exc:
        raise _to_http_exception(exc) from exc


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        return refresh_user_tokens(db, refresh_token=payload.refresh_token)
    except AuthServiceError as exc:
        raise _to_http_exception(exc) from exc


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: LogoutRequest, db: Session = Depends(get_db)) -> Response:
    try:
        logout_user(db, refresh_token=payload.refresh_token)
    except AuthServiceError as exc:
        raise _to_http_exception(exc) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=CurrentUserResponse)
def read_current_user(current_user: User = Depends(get_current_user)) -> CurrentUserResponse:
    return CurrentUserResponse.model_validate(current_user)


def _to_http_exception(exc: AuthServiceError):
    from fastapi import HTTPException

    return HTTPException(status_code=exc.status_code, detail=exc.detail)
