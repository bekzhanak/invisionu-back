from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import json
import socket
from urllib import error, request

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import utc_now
from app.models.applicant import (
    ApplicationAudioExtraction,
    ApplicationDriveEvaluation,
    ApplicationDriveEvaluationStatus,
)

DRIVE_EVALUATOR_PROVIDER = "drive-evaluator"
DRIVE_EVALUATOR_EVALUATE_PATH = "/evaluate"
MAX_ERROR_MESSAGE_LENGTH = 2000


class PresentationEvaluationServiceError(Exception):
    def __init__(self, detail: str, *, retryable: bool = True):
        super().__init__(detail)
        self.detail = detail
        self.retryable = retryable


@dataclass(frozen=True)
class ClaimedApplicationDriveEvaluationJob:
    evaluation_id: int
    application_id: int
    audio_extraction_id: int
    request_payload: dict[str, object]


def enqueue_application_drive_evaluation(db: Session, *, extraction: ApplicationAudioExtraction) -> None:
    evaluation = extraction.presentation_evaluation
    if evaluation is None:
        evaluation = ApplicationDriveEvaluation(
            application_id=extraction.application_id,
            audio_extraction=extraction,
            provider=DRIVE_EVALUATOR_PROVIDER,
        )
        db.add(evaluation)
    else:
        evaluation.audio_extraction_id = extraction.id

    request_payload = _build_evaluation_request_payload(extraction.transcript_text)
    _reset_evaluation_result_fields(evaluation)

    if request_payload is None:
        now = utc_now()
        evaluation.status = ApplicationDriveEvaluationStatus.failed
        evaluation.request_payload = None
        evaluation.error_message = "Extracted transcript does not contain any text to evaluate."
        evaluation.attempt_count = 0
        evaluation.queued_at = now
        evaluation.started_at = None
        evaluation.completed_at = now
        return

    evaluation.status = ApplicationDriveEvaluationStatus.pending
    evaluation.request_payload = request_payload
    evaluation.error_message = None
    evaluation.attempt_count = 0
    evaluation.queued_at = utc_now()
    evaluation.started_at = None
    evaluation.completed_at = None


def claim_next_application_drive_evaluation_job(db: Session) -> ClaimedApplicationDriveEvaluationJob | None:
    statement = (
        select(ApplicationDriveEvaluation)
        .where(ApplicationDriveEvaluation.status == ApplicationDriveEvaluationStatus.pending)
        .order_by(ApplicationDriveEvaluation.queued_at.asc(), ApplicationDriveEvaluation.id.asc())
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    evaluation = db.scalar(statement)
    if evaluation is None:
        return None

    if not isinstance(evaluation.request_payload, dict):
        evaluation.status = ApplicationDriveEvaluationStatus.failed
        evaluation.error_message = "Presentation evaluation job is missing a request payload."
        evaluation.completed_at = utc_now()
        db.commit()
        return None

    evaluation.status = ApplicationDriveEvaluationStatus.processing
    evaluation.started_at = utc_now()
    evaluation.completed_at = None
    evaluation.error_message = None
    evaluation.attempt_count += 1
    db.commit()

    return ClaimedApplicationDriveEvaluationJob(
        evaluation_id=evaluation.id,
        application_id=evaluation.application_id,
        audio_extraction_id=evaluation.audio_extraction_id,
        request_payload=evaluation.request_payload,
    )


def process_next_pending_application_drive_evaluation() -> bool:
    with SessionLocal() as db:
        requeue_stale_application_drive_evaluations(db)
        job = claim_next_application_drive_evaluation_job(db)

    if job is None:
        return False

    process_application_drive_evaluation_job(job)
    return True


def process_application_drive_evaluation_job(job: ClaimedApplicationDriveEvaluationJob) -> None:
    try:
        response_payload = _evaluate_transcript(job.request_payload)
        with SessionLocal() as db:
            mark_application_drive_evaluation_completed(
                db,
                evaluation_id=job.evaluation_id,
                response_payload=response_payload,
            )
    except PresentationEvaluationServiceError as exc:
        with SessionLocal() as db:
            mark_application_drive_evaluation_failed(
                db,
                evaluation_id=job.evaluation_id,
                error_message=exc.detail,
                retryable=exc.retryable,
            )
        raise
    except Exception as exc:
        with SessionLocal() as db:
            mark_application_drive_evaluation_failed(
                db,
                evaluation_id=job.evaluation_id,
                error_message=str(exc),
                retryable=True,
            )
        raise


def requeue_stale_application_drive_evaluations(db: Session) -> None:
    stale_before = utc_now() - timedelta(minutes=settings.drive_evaluation_processing_timeout_minutes)
    statement = select(ApplicationDriveEvaluation).where(
        ApplicationDriveEvaluation.status == ApplicationDriveEvaluationStatus.processing,
        ApplicationDriveEvaluation.started_at.is_not(None),
        ApplicationDriveEvaluation.started_at < stale_before,
    )
    stale_jobs = db.scalars(statement).all()
    if not stale_jobs:
        return

    for evaluation in stale_jobs:
        evaluation.error_message = "Job was re-queued after the worker stopped before completion."
        if evaluation.attempt_count < settings.drive_evaluation_max_attempts:
            evaluation.status = ApplicationDriveEvaluationStatus.pending
            evaluation.queued_at = utc_now()
            evaluation.started_at = None
            evaluation.completed_at = None
        else:
            evaluation.status = ApplicationDriveEvaluationStatus.failed
            evaluation.completed_at = utc_now()
    db.commit()


def mark_application_drive_evaluation_completed(
    db: Session,
    *,
    evaluation_id: int,
    response_payload: dict[str, object],
) -> None:
    evaluation = db.get(ApplicationDriveEvaluation, evaluation_id)
    if evaluation is None:
        raise PresentationEvaluationServiceError(
            f"Presentation evaluation {evaluation_id} was not found.",
            retryable=False,
        )

    summary_payload = _validated_summary_payload(response_payload)
    results_payload = _validated_results_payload(response_payload)
    evaluation.summary_payload = summary_payload
    evaluation.results_payload = results_payload
    evaluation.response_payload = response_payload
    evaluation.status = ApplicationDriveEvaluationStatus.completed
    evaluation.error_message = None
    evaluation.completed_at = utc_now()
    db.commit()


def mark_application_drive_evaluation_failed(
    db: Session,
    *,
    evaluation_id: int,
    error_message: str,
    retryable: bool,
) -> None:
    evaluation = db.get(ApplicationDriveEvaluation, evaluation_id)
    if evaluation is None:
        raise PresentationEvaluationServiceError(
            f"Presentation evaluation {evaluation_id} was not found.",
            retryable=False,
        )

    evaluation.error_message = _truncate_error_message(error_message)
    if retryable and evaluation.attempt_count < settings.drive_evaluation_max_attempts:
        evaluation.status = ApplicationDriveEvaluationStatus.pending
        evaluation.queued_at = utc_now()
        evaluation.started_at = None
        evaluation.completed_at = None
    else:
        evaluation.status = ApplicationDriveEvaluationStatus.failed
        evaluation.completed_at = utc_now()
    db.commit()


def _build_evaluation_request_payload(transcript_text: str | None) -> dict[str, object] | None:
    if not isinstance(transcript_text, str):
        return None

    normalized = transcript_text.strip()
    if not normalized:
        return None
    return {"text": normalized}


def _evaluate_transcript(payload: dict[str, object]) -> dict[str, object]:
    url = f"{settings.drive_evaluator_base_url.rstrip('/')}{DRIVE_EVALUATOR_EVALUATE_PATH}"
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
        with request.urlopen(req, timeout=settings.drive_evaluation_request_timeout_seconds) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        retryable = exc.code >= 500
        raise PresentationEvaluationServiceError(
            f"DRIVE evaluator rejected the transcript evaluation request: {detail}",
            retryable=retryable,
        ) from exc
    except (error.URLError, TimeoutError, socket.timeout) as exc:
        detail = getattr(exc, "reason", None) or str(exc)
        raise PresentationEvaluationServiceError(
            f"DRIVE evaluator request failed: {detail}",
            retryable=True,
        ) from exc

    try:
        parsed_body = json.loads(body)
    except json.JSONDecodeError as exc:
        raise PresentationEvaluationServiceError("DRIVE evaluator returned invalid JSON.", retryable=False) from exc

    if not isinstance(parsed_body, dict):
        raise PresentationEvaluationServiceError(
            "DRIVE evaluator returned an unexpected response body.",
            retryable=False,
        )
    return parsed_body


def _validated_summary_payload(response_payload: dict[str, object]) -> dict[str, object]:
    summary_payload = response_payload.get("summary")
    if not isinstance(summary_payload, dict):
        raise PresentationEvaluationServiceError(
            "DRIVE evaluator response is missing 'summary'.",
            retryable=False,
        )

    for key, value in summary_payload.items():
        if not isinstance(key, str) or not key.strip():
            raise PresentationEvaluationServiceError(
                "DRIVE evaluator response contains an invalid summary key.",
                retryable=False,
            )
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise PresentationEvaluationServiceError(
                f"DRIVE evaluator response summary field '{key}' is invalid.",
                retryable=False,
            )
    return summary_payload


def _validated_results_payload(response_payload: dict[str, object]) -> list[object]:
    results_payload = response_payload.get("results")
    if not isinstance(results_payload, list):
        raise PresentationEvaluationServiceError(
            "DRIVE evaluator response is missing 'results'.",
            retryable=False,
        )

    for index, result_payload in enumerate(results_payload):
        _validated_result_payload(result_payload, index=index)
    return results_payload


def _validated_result_payload(result_payload: object, *, index: int) -> None:
    if not isinstance(result_payload, dict):
        raise PresentationEvaluationServiceError(
            f"DRIVE evaluator response result at index {index} is invalid.",
            retryable=False,
        )

    highlights_payload = result_payload.get("highlights")
    if not isinstance(highlights_payload, list):
        raise PresentationEvaluationServiceError(
            f"DRIVE evaluator response result {index} is missing 'highlights'.",
            retryable=False,
        )

    for highlight_index, highlight_payload in enumerate(highlights_payload):
        _validated_highlight_payload(highlight_payload, result_index=index, highlight_index=highlight_index)

    _required_string(result_payload, "text", context=f"result {index}")
    _required_string(result_payload, "value_code", context=f"result {index}")
    _required_string(result_payload, "value_name", context=f"result {index}")
    _required_string(result_payload, "reasoning", context=f"result {index}")


def _validated_highlight_payload(
    highlight_payload: object,
    *,
    result_index: int,
    highlight_index: int,
) -> None:
    if not isinstance(highlight_payload, dict):
        raise PresentationEvaluationServiceError(
            f"DRIVE evaluator response highlight {highlight_index} in result {result_index} is invalid.",
            retryable=False,
        )

    start = _required_int(
        highlight_payload,
        "start",
        context=f"highlight {highlight_index} in result {result_index}",
    )
    end = _required_int(
        highlight_payload,
        "end",
        context=f"highlight {highlight_index} in result {result_index}",
    )
    if start < 0 or end < 0 or end < start:
        raise PresentationEvaluationServiceError(
            f"DRIVE evaluator response highlight {highlight_index} in result {result_index} has invalid bounds.",
            retryable=False,
        )

    _required_string(
        highlight_payload,
        "token",
        context=f"highlight {highlight_index} in result {result_index}",
    )
    _required_string(
        highlight_payload,
        "pos_category",
        context=f"highlight {highlight_index} in result {result_index}",
    )


def _required_string(payload: dict[str, object], field_name: str, *, context: str) -> str:
    value = payload.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise PresentationEvaluationServiceError(
            f"DRIVE evaluator response field '{field_name}' is invalid in {context}.",
            retryable=False,
        )
    return value.strip()


def _required_int(payload: dict[str, object], field_name: str, *, context: str) -> int:
    value = payload.get(field_name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise PresentationEvaluationServiceError(
            f"DRIVE evaluator response field '{field_name}' is invalid in {context}.",
            retryable=False,
        )
    return value


def _reset_evaluation_result_fields(evaluation: ApplicationDriveEvaluation) -> None:
    evaluation.summary_payload = None
    evaluation.results_payload = None
    evaluation.response_payload = None


def _truncate_error_message(error_message: str) -> str:
    clean_error = " ".join(error_message.split())
    if len(clean_error) <= MAX_ERROR_MESSAGE_LENGTH:
        return clean_error
    return clean_error[: MAX_ERROR_MESSAGE_LENGTH - 3] + "..."
