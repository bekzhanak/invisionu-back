from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.applicants import router as applications_router
from app.api.v1.candidate_applications import router as candidate_applications_router
from app.api.v1.candidate_cases import router as candidate_cases_router
from app.api.v1.cases import router as cases_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(candidate_applications_router)
api_router.include_router(candidate_cases_router)
api_router.include_router(cases_router)
api_router.include_router(applications_router, prefix="/applications", tags=["applications"])
