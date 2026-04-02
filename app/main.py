from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import inspect

from app.api.router import api_router
from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.models import Applicant
from app.seed.loader import seed_applicants


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.seed_on_startup and inspect(engine).has_table(Applicant.__tablename__):
        with SessionLocal() as session:
            seed_applicants(session, settings.seed_file)

    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["health"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
