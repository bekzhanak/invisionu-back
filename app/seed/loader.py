from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.applicant import (
    Applicant,
    ApplicationStatus,
    CertificateType,
    EnglishExamType,
    Gender,
    IdentityDocumentType,
)


def _load_seed_records(seed_file: Path) -> list[dict]:
    with seed_file.open("r", encoding="utf-8") as file:
        return json.load(file)


def _build_applicant(payload: dict) -> Applicant:
    return Applicant(
        first_name=payload["first_name"],
        last_name=payload["last_name"],
        patronymic=payload.get("patronymic"),
        date_of_birth=date.fromisoformat(payload["date_of_birth"]),
        gender=Gender(payload["gender"]),
        citizenship=payload["citizenship"],
        iin=payload["iin"],
        identity_document_type=IdentityDocumentType(payload["identity_document_type"]),
        document_no=payload["document_no"],
        authority=payload["authority"],
        date_of_issue=date.fromisoformat(payload["date_of_issue"]),
        id_document_file_url=payload["id_document_file_url"],
        address_country=payload["address_country"],
        address_region=payload["address_region"],
        address_city=payload["address_city"],
        address_street=payload["address_street"],
        address_house=payload["address_house"],
        address_apartment=payload.get("address_apartment"),
        mobile_phone=payload["mobile_phone"],
        instagram_handle=payload.get("instagram_handle"),
        telegram_handle=payload.get("telegram_handle"),
        whatsapp_number=payload.get("whatsapp_number"),
        presentation_link=payload["presentation_link"],
        english_exam_type=EnglishExamType(payload["english_exam_type"]),
        english_results_file_url=payload["english_results_file_url"],
        certificate_type=CertificateType(payload["certificate_type"]),
        certificate_file_url=payload["certificate_file_url"],
        parent_details=payload.get("parent_details"),
        additional_documents_urls=payload.get("additional_documents_urls"),
        personality_test_answers=payload["personality_test_answers"],
        application_status=ApplicationStatus(payload.get("application_status", ApplicationStatus.new.value)),
    )


def seed_applicants(db: Session, seed_file: Path) -> None:
    existing_applicant = db.scalar(select(Applicant.id).limit(1))
    if existing_applicant is not None or not seed_file.exists():
        return

    records = _load_seed_records(seed_file)
    db.add_all(_build_applicant(record) for record in records)
    db.commit()
