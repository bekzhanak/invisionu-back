from __future__ import annotations

import logging
import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.security import utc_now
from app.models.applicant import (
    Application,
    ApplicationAudioExtraction,
    ApplicationDriveEvaluation,
    ApplicationFile,
    ApplicationFileCategory,
    ApplicationSection,
    AudioExtractionStatus,
    DecisionStatus,
    FormStatus,
    Gender,
    PipelineStage,
)
from app.models.case import CaseAnswer, CaseAnswerEvaluation
from app.models.user import User
from app.schemas.applicant import (
    AddressSectionPayload,
    ApplicationAdminSummary,
    ApplicationAssessmentPreview,
    ApplicationAssessmentResponse,
    ApplicationCaseAssessmentResponse,
    ApplicationPresentationAssessmentResponse,
    AssessmentStatus,
    ConsentsSectionPayload,
    ContactsSectionPayload,
    EducationSectionPayload,
    FamilySectionPayload,
    IdentitySectionPayload,
    PresentationAssessmentStage,
    ProfileSectionPayload,
    QuestionnaireSectionPayload,
    SocialSupportSectionPayload,
)
from app.services.audio_extraction_service import AudioExtractionServiceError, enqueue_audio_extraction
from app.services.case_service import CaseServiceError, get_current_case_question, send_case_notification_for_application
from app.services.storage_service import (
    StorageServiceError,
    build_application_object_key,
    delete_object,
    generate_download_url,
    object_exists,
    upload_object,
)

logger = logging.getLogger(__name__)


class ApplicationServiceError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


SECTION_FIELD_MAP = {
    ApplicationSection.profile: "profile_data",
    ApplicationSection.identity: "identity_data",
    ApplicationSection.family: "family_data",
    ApplicationSection.address: "address_data",
    ApplicationSection.contacts: "contacts_data",
    ApplicationSection.education: "education_data",
    ApplicationSection.questionnaire: "questionnaire_data",
    ApplicationSection.social_support: "social_support_data",
    ApplicationSection.consents: "consents_data",
}

REQUIRED_SECTIONS = (
    ApplicationSection.profile,
    ApplicationSection.identity,
    ApplicationSection.family,
    ApplicationSection.address,
    ApplicationSection.contacts,
    ApplicationSection.education,
    ApplicationSection.questionnaire,
    ApplicationSection.consents,
)

CATEGORY_SECTION_MAP = {
    ApplicationFileCategory.id_document: ApplicationSection.identity,
    ApplicationFileCategory.presentation_video: ApplicationSection.presentation,
    ApplicationFileCategory.english_results: ApplicationSection.education,
    ApplicationFileCategory.certificate: ApplicationSection.education,
    ApplicationFileCategory.additional_document: ApplicationSection.education,
    ApplicationFileCategory.social_status_document: ApplicationSection.social_support,
    ApplicationFileCategory.father_income_document: ApplicationSection.social_support,
    ApplicationFileCategory.mother_income_document: ApplicationSection.social_support,
    ApplicationFileCategory.guardian_income_document: ApplicationSection.social_support,
}

IMAGE_MIME_TYPES = {
    "image/heic",
    "image/heif",
    "image/jpeg",
    "image/jpg",
    "image/png",
}
IMAGE_EXTENSIONS = {".heic", ".heif", ".jpeg", ".jpg", ".png"}
DOCUMENT_MIME_TYPES = IMAGE_MIME_TYPES | {"application/pdf"}
DOCUMENT_EXTENSIONS = IMAGE_EXTENSIONS | {".pdf"}
VIDEO_MIME_TYPES = {"video/mp4", "video/quicktime", "video/webm"}
VIDEO_EXTENSIONS = {".mov", ".mp4", ".webm"}

REQUIRED_FILE_CATEGORIES = {
    ApplicationFileCategory.id_document,
    ApplicationFileCategory.presentation_video,
    ApplicationFileCategory.english_results,
    ApplicationFileCategory.certificate,
}

SINGLE_FILE_CATEGORIES = REQUIRED_FILE_CATEGORIES | {
    ApplicationFileCategory.social_status_document,
    ApplicationFileCategory.father_income_document,
    ApplicationFileCategory.mother_income_document,
    ApplicationFileCategory.guardian_income_document,
}

ASSESSMENT_STATUS_PRIORITY = {
    AssessmentStatus.not_started: 0,
    AssessmentStatus.completed: 1,
    AssessmentStatus.pending: 2,
    AssessmentStatus.processing: 3,
    AssessmentStatus.failed: 4,
}


def list_applications(
    db: Session,
    search: str | None = None,
    form_status: FormStatus | None = None,
    pipeline_stage: PipelineStage | None = None,
    decision_status: DecisionStatus | None = None,
    city: str | None = None,
    gender: Gender | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Application], int]:
    filters = []

    if search and search.strip():
        search_term = f"%{search.strip()}%"
        filters.append(
            or_(
                Application.first_name.ilike(search_term),
                Application.last_name.ilike(search_term),
                Application.iin.ilike(search_term),
                Application.mobile_phone.ilike(search_term),
            )
        )

    if form_status:
        filters.append(Application.form_status == form_status)

    if pipeline_stage:
        filters.append(Application.pipeline_stage == pipeline_stage)

    if decision_status:
        filters.append(Application.decision_status == decision_status)

    if city and city.strip():
        filters.append(Application.city.ilike(f"%{city.strip()}%"))

    if gender:
        filters.append(Application.gender == gender)

    list_stmt = (
        select(Application)
        .options(
            selectinload(Application.audio_extraction).load_only(
                ApplicationAudioExtraction.status,
            ),
            selectinload(Application.presentation_evaluation).load_only(
                ApplicationDriveEvaluation.status,
                ApplicationDriveEvaluation.summary_payload,
            ),
            selectinload(Application.case_answers)
            .load_only(CaseAnswer.submitted_at)
            .selectinload(CaseAnswer.evaluation)
            .load_only(
                CaseAnswerEvaluation.status,
                CaseAnswerEvaluation.composite,
                CaseAnswerEvaluation.tier,
            ),
        )
        .order_by(Application.updated_at.desc(), Application.id.desc())
    )
    count_stmt = select(func.count()).select_from(Application)

    if filters:
        list_stmt = list_stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    items = db.scalars(list_stmt.offset(offset).limit(limit)).all()
    total = db.scalar(count_stmt) or 0
    return items, total


def get_application(db: Session, application_id: int) -> Application | None:
    statement = (
        select(Application)
        .options(
            selectinload(Application.files),
            selectinload(Application.audio_extraction),
            selectinload(Application.presentation_evaluation),
            selectinload(Application.case_answers).selectinload(CaseAnswer.case_question),
            selectinload(Application.case_answers).selectinload(CaseAnswer.evaluation),
        )
        .where(Application.id == application_id)
    )
    return db.scalar(statement)


def get_application_file_for_application(
    db: Session,
    application: Application,
    file_id: int,
) -> ApplicationFile | None:
    statement = select(ApplicationFile).where(
        ApplicationFile.id == file_id,
        ApplicationFile.application_id == application.id,
    )
    return db.scalar(statement)


def get_application_file_download(
    db: Session,
    application: Application,
    file_id: int,
) -> tuple[ApplicationFile, str, datetime]:
    file_record = get_application_file_for_application(db, application, file_id)
    if file_record is None:
        raise ApplicationServiceError("Application file was not found.", 404)

    try:
        if not object_exists(object_key=file_record.object_key):
            raise ApplicationServiceError("The requested file is missing from object storage.", 404)
        download_url, expires_at = generate_download_url(
            object_key=file_record.object_key,
            original_name=file_record.original_name,
            mime_type=file_record.mime_type,
        )
    except StorageServiceError as exc:
        raise ApplicationServiceError(exc.detail, exc.status_code) from exc

    return file_record, download_url, expires_at


def get_or_create_application_for_user(db: Session, user: User) -> Application:
    statement = (
        select(Application)
        .options(
            selectinload(Application.files),
            selectinload(Application.audio_extraction),
            selectinload(Application.presentation_evaluation),
            selectinload(Application.case_answers).selectinload(CaseAnswer.evaluation),
        )
        .where(Application.user_id == user.id)
    )
    application = db.scalar(statement)
    if application is not None:
        return application

    application = Application(user_id=user.id)
    db.add(application)
    db.commit()
    return get_application(db, application.id) or application


def build_application_admin_summary(application: Application) -> ApplicationAdminSummary:
    return ApplicationAdminSummary.model_validate(application).model_copy(
        update={"assessment_preview": build_application_assessment_preview(application)}
    )


def build_application_assessment_preview(application: Application) -> ApplicationAssessmentPreview:
    case_evaluation = application.current_case_evaluation
    case_status = _assessment_status_from_job(case_evaluation.status if case_evaluation is not None else None)
    presentation = _presentation_assessment_state(
        application.audio_extraction,
        application.presentation_evaluation,
    )

    return ApplicationAssessmentPreview(
        overall_status=_combine_assessment_statuses(case_status, presentation["status"]),
        case_answer_status=case_status,
        case_answer_composite=case_evaluation.composite if case_evaluation is not None else None,
        case_answer_tier=case_evaluation.tier if case_evaluation is not None else None,
        presentation_status=presentation["status"],
        presentation_stage=presentation["stage"],
        presentation_summary=_presentation_summary_payload(application.presentation_evaluation),
    )


def build_application_assessment(application: Application) -> ApplicationAssessmentResponse:
    case_answer = _build_case_assessment_response(application)
    presentation = _build_presentation_assessment_response(application)

    return ApplicationAssessmentResponse(
        application_id=application.id,
        overall_status=_combine_assessment_statuses(case_answer.status, presentation.status),
        case_answer=case_answer,
        presentation=presentation,
    )


def _build_case_assessment_response(application: Application) -> ApplicationCaseAssessmentResponse:
    evaluation = application.current_case_evaluation
    if evaluation is None:
        return ApplicationCaseAssessmentResponse(status=AssessmentStatus.not_started)

    return ApplicationCaseAssessmentResponse(
        status=_assessment_status_from_job(evaluation.status),
        error_message=evaluation.error_message,
        attempt_count=evaluation.attempt_count,
        queued_at=evaluation.queued_at,
        started_at=evaluation.started_at,
        completed_at=evaluation.completed_at,
        response_payload=_response_payload_dict(evaluation.response_payload),
    )


def _build_presentation_assessment_response(application: Application) -> ApplicationPresentationAssessmentResponse:
    presentation = _presentation_assessment_state(
        application.audio_extraction,
        application.presentation_evaluation,
    )

    return ApplicationPresentationAssessmentResponse(
        status=presentation["status"],
        stage=presentation["stage"],
        audio_extraction_status=application.audio_extraction.status if application.audio_extraction is not None else None,
        evaluation_status=(
            application.presentation_evaluation.status if application.presentation_evaluation is not None else None
        ),
        error_message=presentation["error_message"],
        attempt_count=presentation["attempt_count"],
        queued_at=presentation["queued_at"],
        started_at=presentation["started_at"],
        completed_at=presentation["completed_at"],
        response_payload=_response_payload_dict(
            application.presentation_evaluation.response_payload if application.presentation_evaluation is not None else None
        ),
    )


def _presentation_assessment_state(
    extraction: ApplicationAudioExtraction | None,
    evaluation: ApplicationDriveEvaluation | None,
) -> dict[str, Any]:
    if extraction is None and evaluation is None:
        return {
            "status": AssessmentStatus.not_started,
            "stage": None,
            "error_message": None,
            "attempt_count": None,
            "queued_at": None,
            "started_at": None,
            "completed_at": None,
        }

    if extraction is not None and extraction.status is not AudioExtractionStatus.completed:
        return {
            "status": _assessment_status_from_job(extraction.status),
            "stage": PresentationAssessmentStage.audio_extraction,
            "error_message": extraction.error_message,
            "attempt_count": extraction.attempt_count,
            "queued_at": extraction.queued_at,
            "started_at": extraction.started_at,
            "completed_at": extraction.completed_at,
        }

    if evaluation is None:
        return {
            "status": AssessmentStatus.not_started,
            "stage": PresentationAssessmentStage.evaluation,
            "error_message": None,
            "attempt_count": None,
            "queued_at": None,
            "started_at": None,
            "completed_at": None,
        }

    return {
        "status": _assessment_status_from_job(evaluation.status),
        "stage": PresentationAssessmentStage.evaluation,
        "error_message": evaluation.error_message,
        "attempt_count": evaluation.attempt_count,
        "queued_at": evaluation.queued_at,
        "started_at": evaluation.started_at,
        "completed_at": evaluation.completed_at,
    }


def _presentation_summary_payload(evaluation: ApplicationDriveEvaluation | None) -> dict[str, Any] | None:
    if evaluation is None or not isinstance(evaluation.summary_payload, dict):
        return None
    return evaluation.summary_payload


def _combine_assessment_statuses(*statuses: AssessmentStatus) -> AssessmentStatus:
    return max(statuses, key=ASSESSMENT_STATUS_PRIORITY.__getitem__)


def _assessment_status_from_job(status: object | None) -> AssessmentStatus:
    if status is None:
        return AssessmentStatus.not_started

    raw_status = getattr(status, "value", status)
    return AssessmentStatus(str(raw_status))


def _response_payload_dict(payload: object) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return None
    return payload


def update_profile_section(db: Session, application: Application, payload: ProfileSectionPayload) -> Application:
    application.profile_data = payload.model_dump(mode="json")
    application.first_name = payload.first_name
    application.last_name = payload.last_name
    application.gender = payload.gender
    application.current_section = ApplicationSection.profile
    return _commit_and_reload(db, application)


def update_identity_section(db: Session, application: Application, payload: IdentitySectionPayload) -> Application:
    application.identity_data = payload.model_dump(mode="json")
    application.iin = payload.iin
    application.current_section = ApplicationSection.identity
    return _commit_and_reload(db, application)


def update_family_section(db: Session, application: Application, payload: FamilySectionPayload) -> Application:
    application.family_data = payload.model_dump(mode="json")
    application.current_section = ApplicationSection.family
    return _commit_and_reload(db, application)


def update_address_section(db: Session, application: Application, payload: AddressSectionPayload) -> Application:
    application.address_data = payload.model_dump(mode="json")
    application.city = payload.city
    application.current_section = ApplicationSection.address
    return _commit_and_reload(db, application)


def update_contacts_section(db: Session, application: Application, payload: ContactsSectionPayload) -> Application:
    application.contacts_data = payload.model_dump(mode="json")
    application.mobile_phone = payload.mobile_phone
    application.current_section = ApplicationSection.contacts
    return _commit_and_reload(db, application)


def update_education_section(db: Session, application: Application, payload: EducationSectionPayload) -> Application:
    application.education_data = payload.model_dump(mode="json")
    application.current_section = ApplicationSection.education
    return _commit_and_reload(db, application)


def update_questionnaire_section(db: Session, application: Application, payload: QuestionnaireSectionPayload) -> Application:
    application.questionnaire_data = payload.model_dump(mode="json")
    application.current_section = ApplicationSection.questionnaire
    return _commit_and_reload(db, application)


def update_social_support_section(db: Session, application: Application, payload: SocialSupportSectionPayload) -> Application:
    application.social_support_data = payload.model_dump(mode="json")
    application.current_section = ApplicationSection.social_support
    return _commit_and_reload(db, application)


def update_consents_section(db: Session, application: Application, payload: ConsentsSectionPayload) -> Application:
    application.consents_data = payload.model_dump(mode="json")
    application.current_section = ApplicationSection.consents
    return _commit_and_reload(db, application)


def upload_application_file(
    db: Session,
    application: Application,
    *,
    category: ApplicationFileCategory,
    upload: UploadFile,
) -> ApplicationFile:
    if application.form_status is FormStatus.submitted:
        raise ApplicationServiceError("Submitted applications cannot modify files.", 409)

    section = CATEGORY_SECTION_MAP[category]
    original_name, mime_type, size_bytes = _validate_upload(category, upload)
    object_key = build_application_object_key(
        application_id=application.id,
        category=category,
        filename=original_name,
    )
    existing_file = _get_existing_file_by_category(db, application.id, category) if category in SINGLE_FILE_CATEGORIES else None
    old_object_key = existing_file.object_key if existing_file is not None else None

    try:
        upload.file.seek(0)
        upload_object(object_key=object_key, file_obj=upload.file, content_type=mime_type)
    except StorageServiceError as exc:
        raise ApplicationServiceError(exc.detail, exc.status_code) from exc

    try:
        if existing_file is not None:
            existing_file.section = section
            existing_file.object_key = object_key
            existing_file.original_name = original_name
            existing_file.mime_type = mime_type
            existing_file.size_bytes = size_bytes
            file_record = existing_file
        else:
            file_record = ApplicationFile(
                application_id=application.id,
                section=section,
                category=category,
                object_key=object_key,
                original_name=original_name,
                mime_type=mime_type,
                size_bytes=size_bytes,
            )
            db.add(file_record)

        db.commit()
        db.refresh(file_record)
    except Exception:
        db.rollback()
        _delete_object_quietly(object_key)
        raise

    if old_object_key and old_object_key != object_key:
        _delete_object_quietly(old_object_key)

    return file_record


def delete_application_file(db: Session, application: Application, file_id: int) -> None:
    if application.form_status is FormStatus.submitted:
        raise ApplicationServiceError("Submitted applications cannot modify files.", 409)

    file_record = get_application_file_for_application(db, application, file_id)
    if file_record is None:
        raise ApplicationServiceError("Application file was not found.", 404)

    object_key = file_record.object_key
    db.delete(file_record)
    db.commit()
    _delete_object_quietly(object_key)


def submit_application(db: Session, application: Application) -> Application:
    if application.form_status is FormStatus.submitted:
        raise ApplicationServiceError("Application has already been submitted.", 409)

    current_case = get_current_case_question(db)
    if current_case is None:
        raise ApplicationServiceError("No case question has been created yet.", 409)

    missing_sections = [
        section.value for section in REQUIRED_SECTIONS if getattr(application, SECTION_FIELD_MAP[section]) is None
    ]
    missing_files, invalid_files = _validate_required_files(application.files)

    if missing_sections or missing_files or invalid_files:
        detail_parts = []
        if missing_sections:
            detail_parts.append(f"Missing sections: {', '.join(missing_sections)}")
        if missing_files:
            detail_parts.append(f"Missing files: {', '.join(missing_files)}")
        if invalid_files:
            detail_parts.append(f"Uploaded files missing from storage: {', '.join(invalid_files)}")
        raise ApplicationServiceError(". ".join(detail_parts), 422)

    application.form_status = FormStatus.submitted
    application.pipeline_stage = PipelineStage.case_sent
    application.decision_status = DecisionStatus.pending
    submitted_at = utc_now()
    application.submitted_at = submitted_at
    application.case_sent_at = submitted_at
    try:
        enqueue_audio_extraction(db, application=application)
        db.commit()
    except AudioExtractionServiceError as exc:
        db.rollback()
        raise ApplicationServiceError(f"Failed to queue audio extraction: {exc.detail}", 500) from exc
    except Exception:
        db.rollback()
        raise

    updated_application = get_application(db, application.id)
    if updated_application is None:
        raise ApplicationServiceError("Application was not found after submit.", 500)

    try:
        send_case_notification_for_application(updated_application, current_case)
    except CaseServiceError as exc:
        logger.warning("Case notification failed for application %s: %s", updated_application.id, exc.detail)

    return updated_application


def update_decision_status(
    db: Session,
    application: Application,
    decision_status: DecisionStatus,
) -> Application:
    if decision_status is DecisionStatus.pending:
        raise ApplicationServiceError("Decision status must be a final committee outcome.", 422)

    if application.form_status is not FormStatus.submitted:
        raise ApplicationServiceError("Only submitted applications can receive a decision.", 409)

    application.pipeline_stage = PipelineStage.committee_review
    application.decision_status = decision_status
    return _commit_and_reload(db, application)


def mark_decision_sent(db: Session, application: Application) -> Application:
    if application.decision_status is DecisionStatus.pending:
        raise ApplicationServiceError("Set a committee outcome before sending the decision.", 409)

    application.pipeline_stage = PipelineStage.decision_sent
    application.decision_sent_at = utc_now()
    return _commit_and_reload(db, application)


def _commit_and_reload(db: Session, application: Application) -> Application:
    db.commit()
    refreshed = get_application(db, application.id)
    if refreshed is None:
        raise ApplicationServiceError("Application was not found after update.", 500)
    return refreshed


def _get_existing_file_by_category(
    db: Session,
    application_id: int,
    category: ApplicationFileCategory,
) -> ApplicationFile | None:
    statement = select(ApplicationFile).where(
        ApplicationFile.application_id == application_id,
        ApplicationFile.category == category,
    )
    return db.scalar(statement)


def _validate_required_files(files: list[ApplicationFile]) -> tuple[list[str], list[str]]:
    missing_files: list[str] = []
    invalid_files: list[str] = []
    by_category = {file.category: file for file in files}

    for category in sorted(REQUIRED_FILE_CATEGORIES, key=lambda value: value.value):
        file_record = by_category.get(category)
        if file_record is None:
            missing_files.append(category.value)
            continue

        try:
            exists = object_exists(object_key=file_record.object_key)
        except StorageServiceError as exc:
            raise ApplicationServiceError(exc.detail, exc.status_code) from exc
        if not exists:
            invalid_files.append(category.value)

    return missing_files, invalid_files


def _validate_upload(category: ApplicationFileCategory, upload: UploadFile) -> tuple[str, str, int]:
    original_name = Path(upload.filename or "").name
    if not original_name:
        raise ApplicationServiceError("Uploaded file must have a filename.", 422)

    size_bytes = _get_upload_size(upload)
    max_bytes, allowed_mime_types, allowed_extensions = _file_rules(category)
    if size_bytes > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise ApplicationServiceError(f"File exceeds the {limit_mb:.0f} MB limit for {category.value}.", 422)

    extension = Path(original_name).suffix.lower()
    detected_mime_type = _detect_mime_type(upload, original_name)
    if detected_mime_type not in allowed_mime_types or extension not in allowed_extensions:
        raise ApplicationServiceError(f"Unsupported file type for {category.value}.", 422)

    return original_name, detected_mime_type, size_bytes


def _get_upload_size(upload: UploadFile) -> int:
    upload.file.seek(0, 2)
    size_bytes = upload.file.tell()
    upload.file.seek(0)
    return size_bytes


def _detect_mime_type(upload: UploadFile, filename: str) -> str:
    content_type = (upload.content_type or "").lower()
    guessed_type, _ = mimetypes.guess_type(filename)
    guessed_type = (guessed_type or "").lower()

    if content_type and content_type != "application/octet-stream":
        return content_type
    if guessed_type:
        return guessed_type
    raise ApplicationServiceError("Unable to determine the uploaded file type.", 422)


def _file_rules(category: ApplicationFileCategory) -> tuple[int, set[str], set[str]]:
    if category is ApplicationFileCategory.presentation_video:
        return settings.max_video_upload_bytes, VIDEO_MIME_TYPES, VIDEO_EXTENSIONS

    if category is ApplicationFileCategory.id_document:
        return settings.max_document_upload_bytes, DOCUMENT_MIME_TYPES, DOCUMENT_EXTENSIONS

    return settings.max_document_upload_bytes, DOCUMENT_MIME_TYPES, DOCUMENT_EXTENSIONS


def _delete_object_quietly(object_key: str) -> None:
    try:
        delete_object(object_key=object_key)
    except StorageServiceError as exc:
        logger.warning("Failed to delete object %s: %s", object_key, exc.detail)
