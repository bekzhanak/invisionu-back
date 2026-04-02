from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.security import utc_now
from app.models.applicant import Application, DecisionStatus, FormStatus, PipelineStage
from app.models.case import CaseAnswer, CaseQuestion
from app.schemas.case import (
    CaseAnswerPayload,
    CaseAnswerResponse,
    CandidateCaseResponse,
    CaseQuestionResponse,
    build_expires_at,
)
from app.services.drive_score_service import enqueue_case_answer_evaluation
from app.services.email_service import EmailServiceError, send_email

logger = logging.getLogger(__name__)


class CaseServiceError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def list_case_questions(db: Session) -> list[CaseQuestion]:
    statement = select(CaseQuestion).order_by(CaseQuestion.created_at.desc(), CaseQuestion.id.desc())
    return db.scalars(statement).all()


def get_case_question(db: Session, case_id: int) -> CaseQuestion | None:
    return db.get(CaseQuestion, case_id)


def get_current_case_question(db: Session) -> CaseQuestion | None:
    statement = select(CaseQuestion).order_by(CaseQuestion.created_at.desc(), CaseQuestion.id.desc()).limit(1)
    return db.scalar(statement)


def create_case_question(db: Session, *, title: str, prompt: str) -> CaseQuestion:
    case_question = CaseQuestion(title=title, prompt=prompt)
    db.add(case_question)
    db.commit()
    db.refresh(case_question)
    _notify_existing_submitted_applications(db, case_question)
    return case_question


def get_candidate_case_response(db: Session, application: Application) -> CandidateCaseResponse:
    case_question = get_current_case_question(db)
    if case_question is None:
        raise CaseServiceError("No case question has been created yet.", 404)

    answer = _get_case_answer(db, application.id, case_question.id)
    return CandidateCaseResponse(
        case_question=CaseQuestionResponse.model_validate(case_question),
        answer=CaseAnswerResponse.model_validate(answer) if answer else None,
        duration_minutes=settings.case_duration_minutes,
        expires_at=build_expires_at(answer.started_at if answer else None, settings.case_duration_minutes),
    )


def get_application_case_response(db: Session, application: Application) -> CandidateCaseResponse:
    answer = application.current_case_answer
    case_question = answer.case_question if answer is not None else get_current_case_question(db)
    if case_question is None:
        raise CaseServiceError("No case question has been created yet.", 404)

    return CandidateCaseResponse(
        case_question=CaseQuestionResponse.model_validate(case_question),
        answer=CaseAnswerResponse.model_validate(answer) if answer else None,
        duration_minutes=settings.case_duration_minutes,
        expires_at=build_expires_at(answer.started_at if answer else None, settings.case_duration_minutes),
    )


def start_case_for_application(db: Session, application: Application) -> CandidateCaseResponse:
    case_question = get_current_case_question(db)
    if case_question is None:
        raise CaseServiceError("No case question has been created yet.", 404)

    _validate_case_access(application)
    answer = _get_case_answer(db, application.id, case_question.id)
    if answer is None:
        answer = CaseAnswer(
            case_question_id=case_question.id,
            application_id=application.id,
            started_at=utc_now(),
        )
        db.add(answer)
        db.commit()
        db.refresh(answer)
    elif answer.submitted_at is not None:
        raise CaseServiceError("The case has already been submitted.", 409)
    elif answer.started_at is None:
        answer.started_at = utc_now()
        db.commit()
        db.refresh(answer)

    return CandidateCaseResponse(
        case_question=CaseQuestionResponse.model_validate(case_question),
        answer=CaseAnswerResponse.model_validate(answer),
        duration_minutes=settings.case_duration_minutes,
        expires_at=build_expires_at(answer.started_at, settings.case_duration_minutes),
    )


def save_case_answer_progress(db: Session, application: Application, payload: CaseAnswerPayload) -> CandidateCaseResponse:
    case_question = get_current_case_question(db)
    if case_question is None:
        raise CaseServiceError("No case question has been created yet.", 404)

    _validate_case_access(application)
    answer = _get_or_create_started_case_answer(db, application.id, case_question.id)
    _validate_case_window(answer)
    if answer.submitted_at is not None:
        raise CaseServiceError("The case has already been submitted.", 409)

    answer.answer_payload = payload.answer
    db.commit()
    db.refresh(answer)
    return CandidateCaseResponse(
        case_question=CaseQuestionResponse.model_validate(case_question),
        answer=CaseAnswerResponse.model_validate(answer),
        duration_minutes=settings.case_duration_minutes,
        expires_at=build_expires_at(answer.started_at, settings.case_duration_minutes),
    )


def submit_case_answer(db: Session, application: Application, payload: CaseAnswerPayload) -> CandidateCaseResponse:
    case_question = get_current_case_question(db)
    if case_question is None:
        raise CaseServiceError("No case question has been created yet.", 404)

    _validate_case_access(application)
    answer = _get_or_create_started_case_answer(db, application.id, case_question.id)
    if answer.submitted_at is not None:
        raise CaseServiceError("The case has already been submitted.", 409)
    _validate_case_window(answer)

    now = utc_now()
    answer.answer_payload = payload.answer
    answer.submitted_at = now
    application.pipeline_stage = PipelineStage.case_answered
    application.case_answered_at = now
    enqueue_case_answer_evaluation(db, application=application, case_answer=answer)
    db.commit()
    db.refresh(answer)
    return CandidateCaseResponse(
        case_question=CaseQuestionResponse.model_validate(case_question),
        answer=CaseAnswerResponse.model_validate(answer),
        duration_minutes=settings.case_duration_minutes,
        expires_at=build_expires_at(answer.started_at, settings.case_duration_minutes),
    )


def send_case_notification_for_application(application: Application, case_question: CaseQuestion) -> None:
    if application.user is None:
        raise CaseServiceError("Application user is missing for email notification.", 500)

    base_url = settings.frontend_base_url.rstrip("/")
    case_url = base_url or settings.frontend_base_url
    subject = f"Your inVision U case is ready: {case_question.title}"
    text = (
        f"Your inVision U case is ready.\n\n"
        f"Case: {case_question.title}\n"
        f"You will have {settings.case_duration_minutes} minutes once you start.\n"
        f"Open the frontend and complete the case here: {case_url}\n"
    )
    html = (
        "<p>Your inVision U case is ready.</p>"
        f"<p><strong>Case:</strong> {case_question.title}</p>"
        f"<p>You will have {settings.case_duration_minutes} minutes once you start.</p>"
        f'<p><a href="{case_url}">Open the case</a></p>'
    )

    try:
        send_email(
            to_email=application.user.email,
            subject=subject,
            text=text,
            html=html,
        )
    except EmailServiceError as exc:
        raise CaseServiceError(exc.detail, 502) from exc


def _notify_existing_submitted_applications(db: Session, case_question: CaseQuestion) -> None:
    statement = (
        select(Application)
        .options(selectinload(Application.user))
        .where(
            Application.form_status == FormStatus.submitted,
            Application.decision_status == DecisionStatus.pending,
            Application.pipeline_stage.in_((PipelineStage.pending, PipelineStage.case_sent)),
        )
    )
    applications = db.scalars(statement).all()
    if not applications:
        return

    notified_at = utc_now()
    for application in applications:
        application.pipeline_stage = PipelineStage.case_sent
        if application.case_sent_at is None:
            application.case_sent_at = notified_at
    db.commit()

    for application in applications:
        try:
            send_case_notification_for_application(application, case_question)
        except CaseServiceError as exc:
            logger.warning("Case notification failed for application %s: %s", application.id, exc.detail)


def _validate_case_access(application: Application) -> None:
    if application.form_status is not FormStatus.submitted:
        raise CaseServiceError("Submit the application before starting the case.", 409)
    if application.pipeline_stage not in (PipelineStage.case_sent, PipelineStage.case_answered):
        raise CaseServiceError("The case is not available in the current application stage.", 409)


def _get_case_answer(db: Session, application_id: int, case_question_id: int) -> CaseAnswer | None:
    statement = select(CaseAnswer).where(
        CaseAnswer.application_id == application_id,
        CaseAnswer.case_question_id == case_question_id,
    )
    return db.scalar(statement)


def _get_or_create_started_case_answer(db: Session, application_id: int, case_question_id: int) -> CaseAnswer:
    answer = _get_case_answer(db, application_id, case_question_id)
    if answer is None:
        answer = CaseAnswer(
            case_question_id=case_question_id,
            application_id=application_id,
            started_at=utc_now(),
        )
        db.add(answer)
        db.commit()
        db.refresh(answer)
        return answer

    if answer.started_at is None:
        answer.started_at = utc_now()
        db.commit()
        db.refresh(answer)
    return answer


def _validate_case_window(answer: CaseAnswer) -> None:
    if answer.started_at is None:
        raise CaseServiceError("The case has not been started yet.", 409)

    expires_at = answer.started_at + timedelta(minutes=settings.case_duration_minutes)
    if utc_now() > expires_at:
        raise CaseServiceError("The case duration has expired.", 409)
