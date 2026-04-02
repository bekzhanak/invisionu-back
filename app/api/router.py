from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.applicants import router as applicants_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(applicants_router, prefix="/applicants", tags=["applicants"])
