from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum as SQLEnum, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.applicant import Application


class CaseAnswerEvaluationStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class CaseQuestion(Base):
    __tablename__ = "case_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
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

    answers: Mapped[list["CaseAnswer"]] = relationship(
        back_populates="case_question",
        cascade="all, delete-orphan",
        order_by="CaseAnswer.created_at.desc()",
    )


class CaseAnswer(Base):
    __tablename__ = "case_answers"
    __table_args__ = (UniqueConstraint("application_id", "case_question_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_question_id: Mapped[int] = mapped_column(
        ForeignKey("case_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    answer_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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

    case_question: Mapped[CaseQuestion] = relationship(back_populates="answers")
    application: Mapped["Application"] = relationship(back_populates="case_answers")
    evaluation: Mapped["CaseAnswerEvaluation | None"] = relationship(
        back_populates="case_answer",
        cascade="all, delete-orphan",
        uselist=False,
    )


class CaseAnswerEvaluation(Base):
    __tablename__ = "case_answer_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_answer_id: Mapped[int] = mapped_column(
        ForeignKey("case_answers.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(100), nullable=False, default="drive-score")
    status: Mapped[CaseAnswerEvaluationStatus] = mapped_column(
        SQLEnum(CaseAnswerEvaluationStatus, name="case_answer_evaluation_status_enum", native_enum=False),
        nullable=False,
        default=CaseAnswerEvaluationStatus.pending,
        index=True,
    )
    request_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    response_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    candidate_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    candidate_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    disciplined_resilience: Mapped[float | None] = mapped_column(Float, nullable=True)
    responsible_innovation: Mapped[float | None] = mapped_column(Float, nullable=True)
    insightful_vision: Mapped[float | None] = mapped_column(Float, nullable=True)
    values_driven_leadership: Mapped[float | None] = mapped_column(Float, nullable=True)
    entrepreneurial_execution: Mapped[float | None] = mapped_column(Float, nullable=True)
    composite: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    tier: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    authenticity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    growth_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_hidden_talent: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    form_features: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    shap_explanation: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    processing_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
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

    case_answer: Mapped[CaseAnswer] = relationship(back_populates="evaluation")
