from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.applicant import (
    ApplicationStatus,
    CertificateType,
    EnglishExamType,
    Gender,
    IdentityDocumentType,
)


class ApplicantDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    patronymic: str | None
    full_name: str
    date_of_birth: date
    gender: Gender
    citizenship: str
    iin: str
    identity_document_type: IdentityDocumentType
    document_no: str
    authority: str
    date_of_issue: date
    id_document_file_url: str
    address_country: str
    address_region: str
    address_city: str
    address_street: str
    address_house: str
    address_apartment: str | None
    mobile_phone: str
    instagram_handle: str | None
    telegram_handle: str | None
    whatsapp_number: str | None
    presentation_link: str
    english_exam_type: EnglishExamType
    english_results_file_url: str
    certificate_type: CertificateType
    certificate_file_url: str
    parent_details: dict[str, Any] | None
    additional_documents_urls: list[str] | None
    personality_test_answers: dict[str, Any]
    application_status: ApplicationStatus
    created_at: datetime
    updated_at: datetime


class ApplicantListResponse(BaseModel):
    items: list[ApplicantDetail]
    total: int
    limit: int
    offset: int
