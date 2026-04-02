from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from faster_whisper import WhisperModel

from app.core.config import settings


class TranscriptionServiceError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


@dataclass(frozen=True)
class TranscriptionResult:
    text: str


def transcribe_audio(*, audio_path: Path) -> TranscriptionResult:
    model = _get_whisper_model()

    try:
        segments, _ = model.transcribe(
            str(audio_path),
            beam_size=settings.whisper_beam_size,
            vad_filter=settings.whisper_vad_filter,
            condition_on_previous_text=settings.whisper_condition_on_previous_text,
        )
        transcript_parts = [segment.text.strip() for segment in segments if segment.text and segment.text.strip()]
    except Exception as exc:
        raise TranscriptionServiceError(f"Failed to transcribe audio with faster-whisper: {exc}") from exc

    return TranscriptionResult(text="\n".join(transcript_parts))


@lru_cache(maxsize=1)
def _get_whisper_model() -> WhisperModel:
    cache_dir = Path(settings.whisper_model_cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)

    return WhisperModel(
        settings.whisper_model_size,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
        cpu_threads=settings.whisper_cpu_threads,
        download_root=str(cache_dir),
    )
