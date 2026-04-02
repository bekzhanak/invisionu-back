from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.applicant import Applicant, ApplicationStatus, Gender


def list_applicants(
    db: Session,
    search: str | None = None,
    application_status: ApplicationStatus | None = None,
    city: str | None = None,
    gender: Gender | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Applicant], int]:
    filters = []

    if search and search.strip():
        search_term = f"%{search.strip()}%"
        filters.append(
            or_(
                Applicant.first_name.ilike(search_term),
                Applicant.last_name.ilike(search_term),
                Applicant.iin.ilike(search_term),
                Applicant.mobile_phone.ilike(search_term),
            )
        )

    if application_status:
        filters.append(Applicant.application_status == application_status)

    if city and city.strip():
        filters.append(Applicant.address_city.ilike(f"%{city.strip()}%"))

    if gender:
        filters.append(Applicant.gender == gender)

    list_stmt = select(Applicant).order_by(Applicant.last_name.asc(), Applicant.first_name.asc())
    count_stmt = select(func.count()).select_from(Applicant)

    if filters:
        list_stmt = list_stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    items = db.scalars(list_stmt.offset(offset).limit(limit)).all()
    total = db.scalar(count_stmt) or 0
    return items, total


def get_applicant(db: Session, applicant_id: int) -> Applicant | None:
    return db.get(Applicant, applicant_id)
