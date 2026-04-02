from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CaseQuestionCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    prompt: str = Field(min_length=1)


class CaseQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    prompt: str
    created_at: datetime
    updated_at: datetime


class CaseQuestionListResponse(BaseModel):
    items: list[CaseQuestionResponse]


class CaseAnswerPayload(BaseModel):
    answer: dict[str, Any] = Field(default_factory=dict)


class CaseAnswerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_question_id: int
    application_id: int
    answer_payload: dict[str, Any] | None
    started_at: datetime | None
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class CandidateCaseResponse(BaseModel):
    case_question: CaseQuestionResponse
    answer: CaseAnswerResponse | None
    duration_minutes: int
    expires_at: datetime | None


def build_expires_at(started_at: datetime | None, duration_minutes: int) -> datetime | None:
    if started_at is None:
        return None
    return started_at + timedelta(minutes=duration_minutes)
