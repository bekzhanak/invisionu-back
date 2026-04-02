from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.applicant import ApplicationStatus, Gender
from app.schemas.applicant import ApplicantDetail, ApplicantListResponse
from app.services.applicant_service import get_applicant, list_applicants

router = APIRouter()


@router.get("", response_model=ApplicantListResponse)
def read_applicants(
    search: str | None = Query(default=None, description="Search by name, IIN, or phone"),
    application_status: ApplicationStatus | None = Query(default=None, alias="status"),
    city: str | None = Query(default=None),
    gender: Gender | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ApplicantListResponse:
    items, total = list_applicants(
        db=db,
        search=search,
        application_status=application_status,
        city=city,
        gender=gender,
        limit=limit,
        offset=offset,
    )
    return ApplicantListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{applicant_id}", response_model=ApplicantDetail)
def read_applicant(applicant_id: int, db: Session = Depends(get_db)) -> ApplicantDetail:
    applicant = get_applicant(db, applicant_id)
    if applicant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Applicant {applicant_id} was not found.",
        )
    return applicant
