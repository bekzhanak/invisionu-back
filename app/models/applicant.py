from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any

from sqlalchemy import Date, DateTime, Enum as SQLEnum, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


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


class ApplicationStatus(str, Enum):
    new = "new"
    in_review = "in_review"
    shortlisted = "shortlisted"
    rejected = "rejected"
    accepted = "accepted"


class Applicant(Base):
    __tablename__ = "applicants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    patronymic: Mapped[str | None] = mapped_column(String(100), nullable=True)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    gender: Mapped[Gender] = mapped_column(
        SQLEnum(Gender, name="gender_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    citizenship: Mapped[str] = mapped_column(String(100), nullable=False)
    iin: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    identity_document_type: Mapped[IdentityDocumentType] = mapped_column(
        SQLEnum(IdentityDocumentType, name="identity_document_type_enum", native_enum=False),
        nullable=False,
    )
    document_no: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    authority: Mapped[str] = mapped_column(String(255), nullable=False)
    date_of_issue: Mapped[date] = mapped_column(Date, nullable=False)
    id_document_file_url: Mapped[str] = mapped_column(String(500), nullable=False)
    address_country: Mapped[str] = mapped_column(String(100), nullable=False)
    address_region: Mapped[str] = mapped_column(String(100), nullable=False)
    address_city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    address_street: Mapped[str] = mapped_column(String(150), nullable=False)
    address_house: Mapped[str] = mapped_column(String(20), nullable=False)
    address_apartment: Mapped[str | None] = mapped_column(String(20), nullable=True)
    mobile_phone: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    instagram_handle: Mapped[str | None] = mapped_column(String(100), nullable=True)
    telegram_handle: Mapped[str | None] = mapped_column(String(100), nullable=True)
    whatsapp_number: Mapped[str | None] = mapped_column(String(30), nullable=True)
    presentation_link: Mapped[str] = mapped_column(String(500), nullable=False)
    english_exam_type: Mapped[EnglishExamType] = mapped_column(
        SQLEnum(EnglishExamType, name="english_exam_type_enum", native_enum=False),
        nullable=False,
    )
    english_results_file_url: Mapped[str] = mapped_column(String(500), nullable=False)
    certificate_type: Mapped[CertificateType] = mapped_column(
        SQLEnum(CertificateType, name="certificate_type_enum", native_enum=False),
        nullable=False,
    )
    certificate_file_url: Mapped[str] = mapped_column(String(500), nullable=False)
    parent_details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    additional_documents_urls: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    personality_test_answers: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    application_status: Mapped[ApplicationStatus] = mapped_column(
        SQLEnum(ApplicationStatus, name="application_status_enum", native_enum=False),
        nullable=False,
        default=ApplicationStatus.new,
        index=True,
    )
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

    @property
    def full_name(self) -> str:
        return " ".join(part for part in [self.last_name, self.first_name, self.patronymic] if part)
