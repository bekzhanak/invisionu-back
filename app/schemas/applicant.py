from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.applicant import (
    ApplicationFileCategory,
    ApplicationDriveEvaluationStatus,
    ApplicationSection,
    AudioExtractionStatus,
    CertificateType,
    DecisionStatus,
    EnglishExamType,
    FormStatus,
    Gender,
    IdentityDocumentType,
    PipelineStage,
)
from app.models.case import CaseAnswerEvaluationStatus


class AssessmentStatus(str, Enum):
    not_started = "not_started"
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class PresentationAssessmentStage(str, Enum):
    audio_extraction = "audio_extraction"
    evaluation = "evaluation"


class ParentContact(BaseModel):
    last_name: str | None = Field(default=None, max_length=100)
    first_name: str | None = Field(default=None, max_length=100)
    patronymic: str | None = Field(default=None, max_length=100)
    mobile_phone: str | None = Field(default=None, max_length=30)


class ProfileSectionPayload(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    patronymic: str | None = Field(default=None, max_length=100)
    date_of_birth: date
    gender: Gender


class IdentitySectionPayload(BaseModel):
    citizenship: str = Field(min_length=1, max_length=100)
    iin: str = Field(min_length=1, max_length=20)
    identity_document_type: IdentityDocumentType
    document_no: str = Field(min_length=1, max_length=50)
    authority: str = Field(min_length=1, max_length=255)
    date_of_issue: date


class FamilySectionPayload(BaseModel):
    father: ParentContact | None = None
    mother: ParentContact | None = None
    guardian: ParentContact | None = None


class AddressSectionPayload(BaseModel):
    country: str = Field(min_length=1, max_length=100)
    region: str = Field(min_length=1, max_length=100)
    city: str = Field(min_length=1, max_length=100)
    street: str = Field(min_length=1, max_length=150)
    house: str = Field(min_length=1, max_length=20)
    apartment: str | None = Field(default=None, max_length=20)


class ContactsSectionPayload(BaseModel):
    mobile_phone: str = Field(min_length=1, max_length=30)
    instagram_handle: str | None = Field(default=None, max_length=100)
    telegram_handle: str | None = Field(default=None, max_length=100)
    whatsapp_number: str | None = Field(default=None, max_length=30)


class EducationSectionPayload(BaseModel):
    presentation_link: str | None = Field(default=None, max_length=500)
    english_exam_type: EnglishExamType
    certificate_type: CertificateType


class QuestionnaireSectionPayload(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)


class SocialSupportSectionPayload(BaseModel):
    has_social_status_certificate: bool = False
    additional_information: str | None = Field(default=None, max_length=2000)


class ConsentsSectionPayload(BaseModel):
    privacy_policy_accepted: bool
    age_confirmation_accepted: bool

    @field_validator("privacy_policy_accepted", "age_confirmation_accepted")
    @classmethod
    def validate_acceptance(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("This consent must be accepted.")
        return value


class ApplicationFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    section: ApplicationSection
    category: ApplicationFileCategory
    object_key: str
    original_name: str
    mime_type: str
    size_bytes: int
    created_at: datetime


class ApplicationFileAccessResponse(BaseModel):
    file: ApplicationFileResponse
    download_url: str
    expires_at: datetime


class ApplicationAudioExtractionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_file_id: int
    status: AudioExtractionStatus
    audio_mime_type: str | None
    audio_size_bytes: int | None
    error_message: str | None
    attempt_count: int
    queued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class ApplicationCaseEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_answer_id: int
    provider: str
    status: CaseAnswerEvaluationStatus
    candidate_id: str | None
    candidate_name: str | None
    disciplined_resilience: float | None
    responsible_innovation: float | None
    insightful_vision: float | None
    values_driven_leadership: float | None
    entrepreneurial_execution: float | None
    composite: float | None
    tier: str | None
    authenticity_score: float | None
    growth_score: float | None
    is_hidden_talent: bool | None
    form_features: dict[str, Any] | None
    shap_explanation: dict[str, Any] | None
    response_payload: dict[str, Any] | None
    processing_time_ms: int | None
    error_message: str | None
    attempt_count: int
    queued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApplicationDriveEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    audio_extraction_id: int
    provider: str
    status: ApplicationDriveEvaluationStatus
    request_payload: dict[str, Any] | None
    summary_payload: dict[str, Any] | None
    results_payload: list[Any] | None
    response_payload: dict[str, Any] | None
    error_message: str | None
    attempt_count: int
    queued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApplicationAssessmentPreview(BaseModel):
    overall_status: AssessmentStatus
    case_answer_status: AssessmentStatus
    case_answer_composite: float | None = None
    case_answer_tier: str | None = None
    presentation_status: AssessmentStatus
    presentation_stage: PresentationAssessmentStage | None = None
    presentation_summary: dict[str, Any] | None = None


class ApplicationCaseAssessmentResponse(BaseModel):
    status: AssessmentStatus
    error_message: str | None = None
    attempt_count: int | None = None
    queued_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    response_payload: dict[str, Any] | None = None


class ApplicationPresentationAssessmentResponse(BaseModel):
    status: AssessmentStatus
    stage: PresentationAssessmentStage | None = None
    audio_extraction_status: AudioExtractionStatus | None = None
    evaluation_status: ApplicationDriveEvaluationStatus | None = None
    error_message: str | None = None
    attempt_count: int | None = None
    queued_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    response_payload: dict[str, Any] | None = None


class ApplicationAssessmentResponse(BaseModel):
    application_id: int
    overall_status: AssessmentStatus
    case_answer: ApplicationCaseAssessmentResponse
    presentation: ApplicationPresentationAssessmentResponse


class ApplicationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    first_name: str | None
    last_name: str | None
    full_name: str
    iin: str | None
    mobile_phone: str | None
    city: str | None
    gender: Gender | None
    form_status: FormStatus
    pipeline_stage: PipelineStage
    decision_status: DecisionStatus
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApplicationAdminSummary(ApplicationSummary):
    assessment_preview: ApplicationAssessmentPreview | None = None


class ApplicationDetail(ApplicationSummary):
    current_section: ApplicationSection | None
    profile_data: ProfileSectionPayload | None
    identity_data: IdentitySectionPayload | None
    family_data: FamilySectionPayload | None
    address_data: AddressSectionPayload | None
    contacts_data: ContactsSectionPayload | None
    education_data: EducationSectionPayload | None
    questionnaire_data: QuestionnaireSectionPayload | None
    social_support_data: SocialSupportSectionPayload | None
    consents_data: ConsentsSectionPayload | None
    case_sent_at: datetime | None
    case_answered_at: datetime | None
    decision_sent_at: datetime | None
    files: list[ApplicationFileResponse] = Field(default_factory=list)
    audio_extraction: ApplicationAudioExtractionResponse | None = None


class ApplicationAdminDetail(ApplicationDetail):
    current_case_evaluation: ApplicationCaseEvaluationResponse | None = None
    presentation_evaluation: ApplicationDriveEvaluationResponse | None = None


class ApplicationListResponse(BaseModel):
    items: list[ApplicationAdminSummary]
    total: int
    limit: int
    offset: int


class DecisionUpdateRequest(BaseModel):
    decision_status: DecisionStatus

    @field_validator("decision_status")
    @classmethod
    def validate_decision_status(cls, value: DecisionStatus) -> DecisionStatus:
        if value is DecisionStatus.pending:
            raise ValueError("Decision status must be a final committee outcome.")
        return value
