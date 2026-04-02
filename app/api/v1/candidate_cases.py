from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps.auth import require_role
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.case import CandidateCaseResponse, CaseAnswerPayload
from app.services.applicant_service import get_or_create_application_for_user
from app.services.case_service import (
    CaseServiceError,
    get_candidate_case_response,
    save_case_answer_progress,
    start_case_for_application,
    submit_case_answer,
)

router = APIRouter(prefix="/candidate/case", tags=["candidate-case"])


def _candidate_user(current_user: User = Depends(require_role(UserRole.candidate))) -> User:
    return current_user


@router.get("", response_model=CandidateCaseResponse)
def read_current_case(
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> CandidateCaseResponse:
    application = get_or_create_application_for_user(db, current_user)
    try:
        return get_candidate_case_response(db, application)
    except CaseServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/start", response_model=CandidateCaseResponse)
def start_current_case(
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> CandidateCaseResponse:
    application = get_or_create_application_for_user(db, current_user)
    try:
        return start_case_for_application(db, application)
    except CaseServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.put("/answer", response_model=CandidateCaseResponse)
def save_case_answer(
    payload: CaseAnswerPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> CandidateCaseResponse:
    application = get_or_create_application_for_user(db, current_user)
    try:
        return save_case_answer_progress(db, application, payload)
    except CaseServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/submit", response_model=CandidateCaseResponse)
def submit_current_case(
    payload: CaseAnswerPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> CandidateCaseResponse:
    application = get_or_create_application_for_user(db, current_user)
    try:
        return submit_case_answer(db, application, payload)
    except CaseServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
