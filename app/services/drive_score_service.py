from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import json
import logging
import socket
from urllib import error, request

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import utc_now
from app.models.applicant import Application
from app.models.case import CaseAnswer, CaseAnswerEvaluation, CaseAnswerEvaluationStatus

logger = logging.getLogger(__name__)

DRIVE_SCORE_PROVIDER = "drive-score"
DRIVE_SCORE_EVALUATE_PATH = "/api/v1/evaluate"
MIN_ESSAY_LENGTH = 50
MAX_ERROR_MESSAGE_LENGTH = 2000
TEXT_FIELD_CANDIDATES = ("text", "essay_text", "essay", "answer_text", "response_text", "content")


class DriveScoreServiceError(Exception):
    def __init__(self, detail: str, *, retryable: bool = True):
        super().__init__(detail)
        self.detail = detail
        self.retryable = retryable


@dataclass(frozen=True)
class ClaimedCaseAnswerEvaluationJob:
    evaluation_id: int
    application_id: int
    case_answer_id: int
    request_payload: dict[str, object]


def enqueue_case_answer_evaluation(db: Session, *, application: Application, case_answer: CaseAnswer) -> None:
    evaluation = case_answer.evaluation
    if evaluation is None:
        evaluation = CaseAnswerEvaluation(
            case_answer=case_answer,
            application_id=application.id,
            provider=DRIVE_SCORE_PROVIDER,
        )
        db.add(evaluation)

    request_payload = _build_evaluation_request_payload(application=application, case_answer=case_answer)
    _reset_evaluation_result_fields(evaluation)

    if request_payload is None:
        now = utc_now()
        evaluation.status = CaseAnswerEvaluationStatus.failed
        evaluation.request_payload = None
        evaluation.error_message = "Submitted case answer does not contain a scorable essay text."
        evaluation.attempt_count = 0
        evaluation.queued_at = now
        evaluation.started_at = None
        evaluation.completed_at = now
        return

    evaluation.status = CaseAnswerEvaluationStatus.pending
    evaluation.request_payload = request_payload
    evaluation.error_message = None
    evaluation.attempt_count = 0
    evaluation.queued_at = utc_now()
    evaluation.started_at = None
    evaluation.completed_at = None


def claim_next_case_answer_evaluation_job(db: Session) -> ClaimedCaseAnswerEvaluationJob | None:
    statement = (
        select(CaseAnswerEvaluation)
        .where(CaseAnswerEvaluation.status == CaseAnswerEvaluationStatus.pending)
        .order_by(CaseAnswerEvaluation.queued_at.asc(), CaseAnswerEvaluation.id.asc())
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    evaluation = db.scalar(statement)
    if evaluation is None:
        return None

    if not isinstance(evaluation.request_payload, dict):
        evaluation.status = CaseAnswerEvaluationStatus.failed
        evaluation.error_message = "Evaluation job is missing a request payload."
        evaluation.completed_at = utc_now()
        db.commit()
        return None

    evaluation.status = CaseAnswerEvaluationStatus.processing
    evaluation.started_at = utc_now()
    evaluation.completed_at = None
    evaluation.error_message = None
    evaluation.attempt_count += 1
    db.commit()

    return ClaimedCaseAnswerEvaluationJob(
        evaluation_id=evaluation.id,
        application_id=evaluation.application_id,
        case_answer_id=evaluation.case_answer_id,
        request_payload=evaluation.request_payload,
    )


def process_next_pending_case_answer_evaluation() -> bool:
    with SessionLocal() as db:
        requeue_stale_case_answer_evaluations(db)
        job = claim_next_case_answer_evaluation_job(db)

    if job is None:
        return False

    process_case_answer_evaluation_job(job)
    return True


def process_case_answer_evaluation_job(job: ClaimedCaseAnswerEvaluationJob) -> None:
    try:
        response_payload = _evaluate_case_answer(job.request_payload)
        with SessionLocal() as db:
            mark_case_answer_evaluation_completed(
                db,
                evaluation_id=job.evaluation_id,
                response_payload=response_payload,
            )
    except DriveScoreServiceError as exc:
        with SessionLocal() as db:
            mark_case_answer_evaluation_failed(
                db,
                evaluation_id=job.evaluation_id,
                error_message=exc.detail,
                retryable=exc.retryable,
            )
        raise
    except Exception as exc:
        with SessionLocal() as db:
            mark_case_answer_evaluation_failed(
                db,
                evaluation_id=job.evaluation_id,
                error_message=str(exc),
                retryable=True,
            )
        raise


def requeue_stale_case_answer_evaluations(db: Session) -> None:
    stale_before = utc_now() - timedelta(minutes=settings.drive_score_processing_timeout_minutes)
    statement = select(CaseAnswerEvaluation).where(
        CaseAnswerEvaluation.status == CaseAnswerEvaluationStatus.processing,
        CaseAnswerEvaluation.started_at.is_not(None),
        CaseAnswerEvaluation.started_at < stale_before,
    )
    stale_jobs = db.scalars(statement).all()
    if not stale_jobs:
        return

    for evaluation in stale_jobs:
        evaluation.error_message = "Job was re-queued after the worker stopped before completion."
        if evaluation.attempt_count < settings.drive_score_max_attempts:
            evaluation.status = CaseAnswerEvaluationStatus.pending
            evaluation.queued_at = utc_now()
            evaluation.started_at = None
            evaluation.completed_at = None
        else:
            evaluation.status = CaseAnswerEvaluationStatus.failed
            evaluation.completed_at = utc_now()
    db.commit()


def mark_case_answer_evaluation_completed(
    db: Session,
    *,
    evaluation_id: int,
    response_payload: dict[str, object],
) -> None:
    evaluation = db.get(CaseAnswerEvaluation, evaluation_id)
    if evaluation is None:
        raise DriveScoreServiceError(f"Case answer evaluation {evaluation_id} was not found.", retryable=False)

    drive_scores = _required_dict(response_payload, "drive_scores")
    evaluation.response_payload = response_payload
    evaluation.candidate_id = _required_string(response_payload, "candidate_id")
    evaluation.candidate_name = _required_string(response_payload, "candidate_name")
    evaluation.disciplined_resilience = _required_number(drive_scores, "disciplined_resilience")
    evaluation.responsible_innovation = _required_number(drive_scores, "responsible_innovation")
    evaluation.insightful_vision = _required_number(drive_scores, "insightful_vision")
    evaluation.values_driven_leadership = _required_number(drive_scores, "values_driven_leadership")
    evaluation.entrepreneurial_execution = _required_number(drive_scores, "entrepreneurial_execution")
    evaluation.composite = _required_number(response_payload, "composite")
    evaluation.tier = _required_string(response_payload, "tier")
    evaluation.authenticity_score = _required_number(response_payload, "authenticity_score")
    evaluation.growth_score = _required_number(response_payload, "growth_score")
    evaluation.is_hidden_talent = _required_bool(response_payload, "is_hidden_talent")
    evaluation.form_features = _optional_dict(response_payload, "form_features")
    evaluation.shap_explanation = _optional_dict(response_payload, "shap_explanation")
    evaluation.processing_time_ms = _required_int(response_payload, "processing_time_ms")
    evaluation.status = CaseAnswerEvaluationStatus.completed
    evaluation.error_message = None
    evaluation.completed_at = utc_now()
    db.commit()


def mark_case_answer_evaluation_failed(
    db: Session,
    *,
    evaluation_id: int,
    error_message: str,
    retryable: bool,
) -> None:
    evaluation = db.get(CaseAnswerEvaluation, evaluation_id)
    if evaluation is None:
        raise DriveScoreServiceError(f"Case answer evaluation {evaluation_id} was not found.", retryable=False)

    evaluation.error_message = _truncate_error_message(error_message)
    if retryable and evaluation.attempt_count < settings.drive_score_max_attempts:
        evaluation.status = CaseAnswerEvaluationStatus.pending
        evaluation.queued_at = utc_now()
        evaluation.started_at = None
        evaluation.completed_at = None
    else:
        evaluation.status = CaseAnswerEvaluationStatus.failed
        evaluation.completed_at = utc_now()
    db.commit()


def _build_evaluation_request_payload(
    *,
    application: Application,
    case_answer: CaseAnswer,
) -> dict[str, object] | None:
    essay_text = _extract_essay_text(case_answer.answer_payload)
    if essay_text is None or len(essay_text) < MIN_ESSAY_LENGTH:
        return None

    candidate_name = application.full_name.strip() or f"application-{application.id}"
    return {
        "candidate_name": candidate_name,
        "essay_text": essay_text,
    }


def _extract_essay_text(answer_payload: dict[str, object] | None) -> str | None:
    if not answer_payload:
        return None

    for field_name in TEXT_FIELD_CANDIDATES:
        candidate_value = answer_payload.get(field_name)
        if isinstance(candidate_value, str):
            normalized = candidate_value.strip()
            if normalized:
                return normalized

    fragments = _collect_text_fragments(answer_payload)
    if not fragments:
        return None
    return "\n\n".join(fragments)


def _collect_text_fragments(value: object) -> list[str]:
    if isinstance(value, str):
        normalized = value.strip()
        return [normalized] if normalized else []

    if isinstance(value, dict):
        fragments: list[str] = []
        for nested_value in value.values():
            fragments.extend(_collect_text_fragments(nested_value))
        return fragments

    if isinstance(value, list):
        fragments: list[str] = []
        for nested_value in value:
            fragments.extend(_collect_text_fragments(nested_value))
        return fragments

    return []


def _evaluate_case_answer(payload: dict[str, object]) -> dict[str, object]:
    url = f"{settings.drive_score_base_url.rstrip('/')}{DRIVE_SCORE_EVALUATE_PATH}"
    request_body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url=url,
        data=request_body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=settings.drive_score_request_timeout_seconds) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        retryable = exc.code >= 500
        raise DriveScoreServiceError(
            f"DRIVE-Score rejected the evaluation request: {detail}",
            retryable=retryable,
        ) from exc
    except (error.URLError, TimeoutError, socket.timeout) as exc:
        detail = getattr(exc, "reason", None) or str(exc)
        raise DriveScoreServiceError(f"DRIVE-Score request failed: {detail}", retryable=True) from exc

    try:
        parsed_body = json.loads(body)
    except json.JSONDecodeError as exc:
        raise DriveScoreServiceError("DRIVE-Score returned invalid JSON.", retryable=False) from exc

    if not isinstance(parsed_body, dict):
        raise DriveScoreServiceError("DRIVE-Score returned an unexpected response body.", retryable=False)
    return parsed_body


def _required_dict(payload: dict[str, object], field_name: str) -> dict[str, object]:
    value = payload.get(field_name)
    if not isinstance(value, dict):
        raise DriveScoreServiceError(f"DRIVE-Score response is missing '{field_name}'.", retryable=False)
    return value


def _optional_dict(payload: dict[str, object], field_name: str) -> dict[str, object] | None:
    value = payload.get(field_name)
    if value is None:
        return None
    if not isinstance(value, dict):
        raise DriveScoreServiceError(f"DRIVE-Score response field '{field_name}' is invalid.", retryable=False)
    return value


def _required_string(payload: dict[str, object], field_name: str) -> str:
    value = payload.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise DriveScoreServiceError(f"DRIVE-Score response is missing '{field_name}'.", retryable=False)
    return value.strip()


def _required_number(payload: dict[str, object], field_name: str) -> float:
    value = payload.get(field_name)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise DriveScoreServiceError(f"DRIVE-Score response field '{field_name}' is invalid.", retryable=False)
    return float(value)


def _required_int(payload: dict[str, object], field_name: str) -> int:
    value = payload.get(field_name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise DriveScoreServiceError(f"DRIVE-Score response field '{field_name}' is invalid.", retryable=False)
    return value


def _required_bool(payload: dict[str, object], field_name: str) -> bool:
    value = payload.get(field_name)
    if not isinstance(value, bool):
        raise DriveScoreServiceError(f"DRIVE-Score response field '{field_name}' is invalid.", retryable=False)
    return value


def _reset_evaluation_result_fields(evaluation: CaseAnswerEvaluation) -> None:
    evaluation.response_payload = None
    evaluation.candidate_id = None
    evaluation.candidate_name = None
    evaluation.disciplined_resilience = None
    evaluation.responsible_innovation = None
    evaluation.insightful_vision = None
    evaluation.values_driven_leadership = None
    evaluation.entrepreneurial_execution = None
    evaluation.composite = None
    evaluation.tier = None
    evaluation.authenticity_score = None
    evaluation.growth_score = None
    evaluation.is_hidden_talent = None
    evaluation.form_features = None
    evaluation.shap_explanation = None
    evaluation.processing_time_ms = None


def _truncate_error_message(error_message: str) -> str:
    clean_error = " ".join(error_message.split())
    if len(clean_error) <= MAX_ERROR_MESSAGE_LENGTH:
        return clean_error
    return clean_error[: MAX_ERROR_MESSAGE_LENGTH - 3] + "..."
