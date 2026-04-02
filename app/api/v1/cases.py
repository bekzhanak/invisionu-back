from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps.auth import require_role
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.case import CaseQuestionCreateRequest, CaseQuestionListResponse, CaseQuestionResponse
from app.services.case_service import CaseServiceError, create_case_question, get_case_question, get_current_case_question, list_case_questions

router = APIRouter(prefix="/cases", tags=["cases"])


def _admissions_user(current_user: User = Depends(require_role(UserRole.admissions))) -> User:
    return current_user


@router.post("", response_model=CaseQuestionResponse, status_code=status.HTTP_201_CREATED)
def create_case(
    payload: CaseQuestionCreateRequest,
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> CaseQuestionResponse:
    try:
        return create_case_question(db, title=payload.title, prompt=payload.prompt)
    except CaseServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("", response_model=CaseQuestionListResponse)
def read_cases(_: User = Depends(_admissions_user), db: Session = Depends(get_db)) -> CaseQuestionListResponse:
    return CaseQuestionListResponse(items=list_case_questions(db))


@router.get("/current", response_model=CaseQuestionResponse)
def read_current_case(_: User = Depends(_admissions_user), db: Session = Depends(get_db)) -> CaseQuestionResponse:
    case_question = get_current_case_question(db)
    if case_question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No case question has been created yet.")
    return case_question


@router.get("/{case_id}", response_model=CaseQuestionResponse)
def read_case(
    case_id: int,
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> CaseQuestionResponse:
    case_question = get_case_question(db, case_id)
    if case_question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case question {case_id} was not found.")
    return case_question
