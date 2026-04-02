from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum as SQLEnum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.case import CaseAnswer, CaseAnswerEvaluation
    from app.models.user import User


class Gender(str, Enum):
    male = "Male"
    female = "Female"


class IdentityDocumentType(str, Enum):
    passport = "Passport"
    id_card = "ID"


class EnglishExamType(str, Enum):
    ielts_60 = "IELTS 6.0"
    toefl_60_78 = "TOEFL iBT 60-78"


class CertificateType(str, Enum):
    unt = "UNT"
    nis_12_grade_certificate = "NIS 12 Grade Certificate"


class FormStatus(str, Enum):
    draft = "draft"
    submitted = "submitted"


class PipelineStage(str, Enum):
    pending = "pending"
    case_sent = "case_sent"
    case_answered = "case_answered"
    committee_review = "committee_review"
    decision_sent = "decision_sent"


class DecisionStatus(str, Enum):
    pending = "pending"
    shortlisted = "shortlisted"
    discussion = "discussion"
    rejected = "rejected"


class ApplicationSection(str, Enum):
    profile = "profile"
    identity = "identity"
    family = "family"
    address = "address"
    contacts = "contacts"
    presentation = "presentation"
    education = "education"
    questionnaire = "questionnaire"
    social_support = "social_support"
    consents = "consents"
    case_response = "case_response"


class ApplicationFileCategory(str, Enum):
    id_document = "id_document"
    presentation_video = "presentation_video"
    english_results = "english_results"
    certificate = "certificate"
    additional_document = "additional_document"
    social_status_document = "social_status_document"
    father_income_document = "father_income_document"
    mother_income_document = "mother_income_document"
    guardian_income_document = "guardian_income_document"


class AudioExtractionStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class ApplicationDriveEvaluationStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    iin: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True)
    mobile_phone: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    gender: Mapped[Gender | None] = mapped_column(
        SQLEnum(Gender, name="gender_enum", native_enum=False),
        nullable=True,
        index=True,
    )
    current_section: Mapped[ApplicationSection | None] = mapped_column(
        SQLEnum(ApplicationSection, name="application_section_enum", native_enum=False),
        nullable=True,
    )
    profile_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    identity_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    family_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    address_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    contacts_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    education_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    questionnaire_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    social_support_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    consents_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    form_status: Mapped[FormStatus] = mapped_column(
        SQLEnum(FormStatus, name="form_status_enum", native_enum=False),
        nullable=False,
        default=FormStatus.draft,
        index=True,
    )
    pipeline_stage: Mapped[PipelineStage] = mapped_column(
        SQLEnum(PipelineStage, name="pipeline_stage_enum", native_enum=False),
        nullable=False,
        default=PipelineStage.pending,
        index=True,
    )
    decision_status: Mapped[DecisionStatus] = mapped_column(
        SQLEnum(DecisionStatus, name="decision_status_enum", native_enum=False),
        nullable=False,
        default=DecisionStatus.pending,
        index=True,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    case_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    case_answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="application")
    files: Mapped[list["ApplicationFile"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="ApplicationFile.created_at.desc()",
    )
    case_answers: Mapped[list["CaseAnswer"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="CaseAnswer.created_at.desc()",
    )
    audio_extraction: Mapped["ApplicationAudioExtraction | None"] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        uselist=False,
    )
    presentation_evaluation: Mapped["ApplicationDriveEvaluation | None"] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        uselist=False,
    )

    @property
    def full_name(self) -> str:
        return " ".join(part for part in [self.last_name, self.first_name] if part)

    @property
    def current_case_answer(self) -> "CaseAnswer | None":
        for answer in self.case_answers:
            if answer.submitted_at is not None:
                return answer
        if self.case_answers:
            return self.case_answers[0]
        return None

    @property
    def current_case_evaluation(self) -> "CaseAnswerEvaluation | None":
        current_case_answer = self.current_case_answer
        if current_case_answer is None:
            return None
        return current_case_answer.evaluation


class ApplicationFile(Base):
    __tablename__ = "application_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    section: Mapped[ApplicationSection] = mapped_column(
        SQLEnum(ApplicationSection, name="application_section_enum", native_enum=False),
        nullable=False,
    )
    category: Mapped[ApplicationFileCategory] = mapped_column(
        SQLEnum(ApplicationFileCategory, name="application_file_category_enum", native_enum=False),
        nullable=False,
    )
    object_key: Mapped[str] = mapped_column(String(500), nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    application: Mapped[Application] = relationship(back_populates="files")


class ApplicationAudioExtraction(Base):
    __tablename__ = "application_audio_extractions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    application_file_id: Mapped[int] = mapped_column(
        ForeignKey("application_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_object_key: Mapped[str] = mapped_column(String(500), nullable=False)
    audio_object_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    audio_mime_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    audio_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transcript_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[AudioExtractionStatus] = mapped_column(
        SQLEnum(AudioExtractionStatus, name="audio_extraction_status_enum", native_enum=False),
        nullable=False,
        default=AudioExtractionStatus.pending,
        index=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    application: Mapped[Application] = relationship(back_populates="audio_extraction")
    application_file: Mapped[ApplicationFile] = relationship()
    presentation_evaluation: Mapped["ApplicationDriveEvaluation | None"] = relationship(
        back_populates="audio_extraction",
        uselist=False,
    )


class ApplicationDriveEvaluation(Base):
    __tablename__ = "application_drive_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    audio_extraction_id: Mapped[int] = mapped_column(
        ForeignKey("application_audio_extractions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(100), nullable=False, default="drive-evaluator")
    status: Mapped[ApplicationDriveEvaluationStatus] = mapped_column(
        SQLEnum(
            ApplicationDriveEvaluationStatus,
            name="application_drive_evaluation_status_enum",
            native_enum=False,
        ),
        nullable=False,
        default=ApplicationDriveEvaluationStatus.pending,
        index=True,
    )
    request_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    summary_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    results_payload: Mapped[list[object] | None] = mapped_column(JSONB, nullable=True)
    response_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    application: Mapped[Application] = relationship(back_populates="presentation_evaluation")
    audio_extraction: Mapped[ApplicationAudioExtraction] = relationship(back_populates="presentation_evaluation")
