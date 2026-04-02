from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps.auth import require_role
from app.core.database import get_db
from app.models.applicant import DecisionStatus, FormStatus, Gender, PipelineStage
from app.models.user import User, UserRole
from app.schemas.applicant import (
    ApplicationAdminDetail,
    ApplicationAssessmentResponse,
    ApplicationFileAccessResponse,
    ApplicationFileResponse,
    ApplicationListResponse,
    DecisionUpdateRequest,
)
from app.schemas.case import CandidateCaseResponse
from app.services.applicant_service import (
    ApplicationServiceError,
    build_application_admin_summary,
    build_application_assessment,
    get_application,
    get_application_file_download,
    list_applications,
    mark_decision_sent,
    update_decision_status,
)
from app.services.case_service import CaseServiceError, get_application_case_response

router = APIRouter()


def _admissions_user(current_user: User = Depends(require_role(UserRole.admissions))) -> User:
    return current_user


@router.get("", response_model=ApplicationListResponse)
def read_applications(
    search: str | None = Query(default=None, description="Search by name, IIN, or phone"),
    form_status: FormStatus | None = Query(default=None, alias="formStatus"),
    pipeline_stage: PipelineStage | None = Query(default=None, alias="pipelineStage"),
    decision_status: DecisionStatus | None = Query(default=None, alias="decisionStatus"),
    city: str | None = Query(default=None),
    gender: Gender | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> ApplicationListResponse:
    items, total = list_applications(
        db=db,
        search=search,
        form_status=form_status,
        pipeline_stage=pipeline_stage,
        decision_status=decision_status,
        city=city,
        gender=gender,
        limit=limit,
        offset=offset,
    )
    return ApplicationListResponse(
        items=[build_application_admin_summary(application) for application in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{application_id}", response_model=ApplicationAdminDetail)
def read_application(
    application_id: int,
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> ApplicationAdminDetail:
    application = get_application(db, application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} was not found.",
        )
    return application


@router.get("/{application_id}/assessment", response_model=ApplicationAssessmentResponse)
def read_application_assessment(
    application_id: int,
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> ApplicationAssessmentResponse:
    application = get_application(db, application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} was not found.",
        )
    return build_application_assessment(application)


@router.get("/{application_id}/case", response_model=CandidateCaseResponse)
def read_application_case(
    application_id: int,
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> CandidateCaseResponse:
    application = get_application(db, application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} was not found.",
        )

    try:
        return get_application_case_response(db, application)
    except CaseServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/{application_id}/decision", response_model=ApplicationAdminDetail)
def decide_application(
    application_id: int,
    payload: DecisionUpdateRequest,
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> ApplicationAdminDetail:
    application = get_application(db, application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} was not found.",
        )

    try:
        return update_decision_status(db, application=application, decision_status=payload.decision_status)
    except ApplicationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/{application_id}/send-decision", response_model=ApplicationAdminDetail)
def send_application_decision(
    application_id: int,
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> ApplicationAdminDetail:
    application = get_application(db, application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} was not found.",
        )

    try:
        return mark_decision_sent(db, application=application)
    except ApplicationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/{application_id}/files/{file_id}/download", response_model=ApplicationFileAccessResponse)
def read_application_file_download(
    application_id: int,
    file_id: int,
    _: User = Depends(_admissions_user),
    db: Session = Depends(get_db),
) -> ApplicationFileAccessResponse:
    application = get_application(db, application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} was not found.",
        )

    try:
        file_record, download_url, expires_at = get_application_file_download(db, application=application, file_id=file_id)
    except ApplicationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return ApplicationFileAccessResponse(
        file=ApplicationFileResponse.model_validate(file_record),
        download_url=download_url,
        expires_at=expires_at,
    )
