from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import utc_now
from app.models.applicant import (
    Application,
    ApplicationAudioExtraction,
    ApplicationFile,
    ApplicationFileCategory,
    AudioExtractionStatus,
)
from app.services.storage_service import (
    StorageServiceError,
    build_application_audio_object_key,
    delete_object,
    download_object,
    upload_object,
)
from app.services.presentation_evaluation_service import enqueue_application_drive_evaluation
from app.services.transcription_service import transcribe_audio

logger = logging.getLogger(__name__)

AUDIO_CONTENT_TYPE = "audio/wav"
MAX_ERROR_MESSAGE_LENGTH = 2000


class AudioExtractionServiceError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


@dataclass(frozen=True)
class ClaimedAudioExtractionJob:
    extraction_id: int
    application_id: int
    source_object_key: str


def enqueue_audio_extraction(db: Session, *, application: Application) -> None:
    video_file = _get_presentation_video_file(application.files)
    extraction = application.audio_extraction
    if extraction is None:
        extraction = ApplicationAudioExtraction(
            application=application,
            application_file_id=video_file.id,
            source_object_key=video_file.object_key,
            status=AudioExtractionStatus.pending,
            attempt_count=0,
            queued_at=utc_now(),
        )
        db.add(extraction)
        return

    extraction.application_file_id = video_file.id
    extraction.source_object_key = video_file.object_key
    extraction.audio_object_key = None
    extraction.audio_mime_type = None
    extraction.audio_size_bytes = None
    extraction.transcript_text = None
    extraction.status = AudioExtractionStatus.pending
    extraction.error_message = None
    extraction.attempt_count = 0
    extraction.queued_at = utc_now()
    extraction.started_at = None
    extraction.completed_at = None


def claim_next_audio_extraction_job(db: Session) -> ClaimedAudioExtractionJob | None:
    statement = (
        select(ApplicationAudioExtraction)
        .where(ApplicationAudioExtraction.status == AudioExtractionStatus.pending)
        .order_by(ApplicationAudioExtraction.queued_at.asc(), ApplicationAudioExtraction.id.asc())
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    extraction = db.scalar(statement)
    if extraction is None:
        return None

    extraction.status = AudioExtractionStatus.processing
    extraction.started_at = utc_now()
    extraction.completed_at = None
    extraction.error_message = None
    extraction.attempt_count += 1
    db.commit()

    return ClaimedAudioExtractionJob(
        extraction_id=extraction.id,
        application_id=extraction.application_id,
        source_object_key=extraction.source_object_key,
    )


def process_next_pending_audio_extraction() -> bool:
    with SessionLocal() as db:
        requeue_stale_audio_extractions(db)
        job = claim_next_audio_extraction_job(db)

    if job is None:
        return False

    process_audio_extraction_job(job)
    return True


def process_audio_extraction_job(job: ClaimedAudioExtractionJob) -> None:
    audio_object_key: str | None = None

    try:
        with TemporaryDirectory(prefix="application-audio-extraction-") as tmp_dir:
            tmp_path = Path(tmp_dir)
            source_suffix = Path(job.source_object_key).suffix.lower() or ".bin"
            video_path = tmp_path / f"source{source_suffix}"
            audio_path = tmp_path / "presentation.wav"

            download_object(object_key=job.source_object_key, destination_path=video_path)
            _extract_audio_from_video(video_path=video_path, audio_path=audio_path)

            audio_object_key = build_application_audio_object_key(application_id=job.application_id)
            with audio_path.open("rb") as audio_file:
                upload_object(
                    object_key=audio_object_key,
                    file_obj=audio_file,
                    content_type=AUDIO_CONTENT_TYPE,
                )
            audio_size_bytes = audio_path.stat().st_size
            transcription_result = transcribe_audio(audio_path=audio_path)

        with SessionLocal() as db:
            mark_audio_extraction_completed(
                db,
                extraction_id=job.extraction_id,
                audio_object_key=audio_object_key,
                audio_mime_type=AUDIO_CONTENT_TYPE,
                audio_size_bytes=audio_size_bytes,
                transcript_text=transcription_result.text,
            )
    except Exception as exc:
        if audio_object_key:
            _delete_object_quietly(audio_object_key)
        with SessionLocal() as db:
            mark_audio_extraction_failed(db, extraction_id=job.extraction_id, error_message=str(exc))
        raise


def requeue_stale_audio_extractions(db: Session) -> None:
    stale_before = utc_now() - timedelta(minutes=settings.audio_extraction_processing_timeout_minutes)
    statement = select(ApplicationAudioExtraction).where(
        ApplicationAudioExtraction.status == AudioExtractionStatus.processing,
        ApplicationAudioExtraction.started_at.is_not(None),
        ApplicationAudioExtraction.started_at < stale_before,
    )
    stale_jobs = db.scalars(statement).all()
    if not stale_jobs:
        return

    for extraction in stale_jobs:
        extraction.error_message = "Job was re-queued after the worker stopped before completion."
        if extraction.attempt_count < settings.audio_extraction_max_attempts:
            extraction.status = AudioExtractionStatus.pending
            extraction.queued_at = utc_now()
            extraction.started_at = None
            extraction.completed_at = None
        else:
            extraction.status = AudioExtractionStatus.failed
            extraction.completed_at = utc_now()
    db.commit()


def mark_audio_extraction_completed(
    db: Session,
    *,
    extraction_id: int,
    audio_object_key: str,
    audio_mime_type: str,
    audio_size_bytes: int,
    transcript_text: str,
) -> None:
    extraction = db.get(ApplicationAudioExtraction, extraction_id)
    if extraction is None:
        raise AudioExtractionServiceError(f"Audio extraction {extraction_id} was not found.")

    extraction.audio_object_key = audio_object_key
    extraction.audio_mime_type = audio_mime_type
    extraction.audio_size_bytes = audio_size_bytes
    extraction.transcript_text = transcript_text
    extraction.status = AudioExtractionStatus.completed
    extraction.error_message = None
    extraction.completed_at = utc_now()
    enqueue_application_drive_evaluation(db, extraction=extraction)
    db.commit()


def mark_audio_extraction_failed(db: Session, *, extraction_id: int, error_message: str) -> None:
    extraction = db.get(ApplicationAudioExtraction, extraction_id)
    if extraction is None:
        raise AudioExtractionServiceError(f"Audio extraction {extraction_id} was not found.")

    extraction.error_message = _truncate_error_message(error_message)
    if extraction.attempt_count < settings.audio_extraction_max_attempts:
        extraction.status = AudioExtractionStatus.pending
        extraction.queued_at = utc_now()
        extraction.started_at = None
        extraction.completed_at = None
    else:
        extraction.status = AudioExtractionStatus.failed
        extraction.completed_at = utc_now()
    db.commit()


def _extract_audio_from_video(*, video_path: Path, audio_path: Path) -> None:
    command = [
        settings.ffmpeg_binary,
        "-nostdin",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        str(settings.extracted_audio_sample_rate_hz),
        "-ac",
        str(settings.extracted_audio_channels),
        str(audio_path),
    ]

    try:
        completed = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise AudioExtractionServiceError(f"ffmpeg binary '{settings.ffmpeg_binary}' was not found.") from exc
    except subprocess.CalledProcessError as exc:
        error_output = (exc.stderr or exc.stdout or "").strip()
        raise AudioExtractionServiceError(
            f"ffmpeg failed to extract audio: {error_output or 'unknown error'}"
        ) from exc

    if not audio_path.exists() or audio_path.stat().st_size == 0:
        output = (completed.stderr or completed.stdout or "").strip()
        raise AudioExtractionServiceError(f"ffmpeg did not produce an audio file: {output or 'empty output'}")


def _get_presentation_video_file(files: list[ApplicationFile]) -> ApplicationFile:
    for file_record in files:
        if file_record.category is ApplicationFileCategory.presentation_video:
            return file_record
    raise AudioExtractionServiceError("The submitted application is missing a presentation video.")


def _delete_object_quietly(object_key: str) -> None:
    try:
        delete_object(object_key=object_key)
    except StorageServiceError as exc:
        logger.warning("Failed to delete extracted audio object %s: %s", object_key, exc.detail)


def _truncate_error_message(error_message: str) -> str:
    clean_error = " ".join(error_message.split())
    if len(clean_error) <= MAX_ERROR_MESSAGE_LENGTH:
        return clean_error
    return clean_error[: MAX_ERROR_MESSAGE_LENGTH - 3] + "..."
