from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps.auth import require_role
from app.core.database import get_db
from app.models.applicant import ApplicationFileCategory
from app.models.user import User, UserRole
from app.schemas.applicant import (
    AddressSectionPayload,
    ApplicationFileAccessResponse,
    ApplicationDetail,
    ApplicationFileResponse,
    ConsentsSectionPayload,
    ContactsSectionPayload,
    EducationSectionPayload,
    FamilySectionPayload,
    IdentitySectionPayload,
    ProfileSectionPayload,
    QuestionnaireSectionPayload,
    SocialSupportSectionPayload,
)
from app.services.applicant_service import (
    ApplicationServiceError,
    delete_application_file,
    get_application_file_download,
    get_or_create_application_for_user,
    submit_application,
    upload_application_file,
    update_address_section,
    update_consents_section,
    update_contacts_section,
    update_education_section,
    update_family_section,
    update_identity_section,
    update_profile_section,
    update_questionnaire_section,
    update_social_support_section,
)

router = APIRouter(prefix="/candidate/application", tags=["candidate-application"])


def _get_candidate_application(db: Session, current_user: User) -> ApplicationDetail:
    return get_or_create_application_for_user(db, current_user)


def _candidate_user(current_user: User = Depends(require_role(UserRole.candidate))) -> User:
    return current_user


@router.get("", response_model=ApplicationDetail)
def read_current_application(
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    return _get_candidate_application(db, current_user)


@router.put("/sections/profile", response_model=ApplicationDetail)
def save_profile_section(
    payload: ProfileSectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_profile_section(db, application=application, payload=payload)


@router.put("/sections/identity", response_model=ApplicationDetail)
def save_identity_section(
    payload: IdentitySectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_identity_section(db, application=application, payload=payload)


@router.put("/sections/family", response_model=ApplicationDetail)
def save_family_section(
    payload: FamilySectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_family_section(db, application=application, payload=payload)


@router.put("/sections/address", response_model=ApplicationDetail)
def save_address_section(
    payload: AddressSectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_address_section(db, application=application, payload=payload)


@router.put("/sections/contacts", response_model=ApplicationDetail)
def save_contacts_section(
    payload: ContactsSectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_contacts_section(db, application=application, payload=payload)


@router.put("/sections/education", response_model=ApplicationDetail)
def save_education_section(
    payload: EducationSectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_education_section(db, application=application, payload=payload)


@router.put("/sections/questionnaire", response_model=ApplicationDetail)
def save_questionnaire_section(
    payload: QuestionnaireSectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_questionnaire_section(db, application=application, payload=payload)


@router.put("/sections/social-support", response_model=ApplicationDetail)
def save_social_support_section(
    payload: SocialSupportSectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_social_support_section(db, application=application, payload=payload)


@router.put("/sections/consents", response_model=ApplicationDetail)
def save_consents_section(
    payload: ConsentsSectionPayload,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    return update_consents_section(db, application=application, payload=payload)


@router.post("/files", response_model=ApplicationFileResponse, status_code=status.HTTP_201_CREATED)
def create_application_file(
    category: ApplicationFileCategory = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationFileResponse:
    application = _get_candidate_application(db, current_user)
    try:
        return upload_application_file(db, application=application, category=category, upload=file)
    except ApplicationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.delete("/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_application_file(
    file_id: int,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> Response:
    application = _get_candidate_application(db, current_user)
    try:
        delete_application_file(db, application=application, file_id=file_id)
    except ApplicationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/files/{file_id}/download", response_model=ApplicationFileAccessResponse)
def read_application_file_download(
    file_id: int,
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationFileAccessResponse:
    application = _get_candidate_application(db, current_user)
    try:
        file_record, download_url, expires_at = get_application_file_download(db, application=application, file_id=file_id)
    except ApplicationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return ApplicationFileAccessResponse(
        file=ApplicationFileResponse.model_validate(file_record),
        download_url=download_url,
        expires_at=expires_at,
    )


@router.post("/submit", response_model=ApplicationDetail)
def submit_current_application(
    current_user: User = Depends(_candidate_user),
    db: Session = Depends(get_db),
) -> ApplicationDetail:
    application = _get_candidate_application(db, current_user)
    try:
        return submit_application(db, application=application)
    except ApplicationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
