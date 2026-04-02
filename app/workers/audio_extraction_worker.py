from __future__ import annotations

import argparse
import logging
import time

from app.core.config import settings
from app.services.audio_extraction_service import process_next_pending_audio_extraction
from app.services.presentation_evaluation_service import process_next_pending_application_drive_evaluation

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the application audio extraction and presentation evaluation worker."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Process at most one pending extraction or presentation evaluation job and exit.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    run_worker(once=args.once)


def run_worker(*, once: bool = False) -> None:
    prioritize_audio = True

    while True:
        try:
            processed_job, prioritize_audio = _process_next_job(prioritize_audio=prioritize_audio)
        except Exception:
            logger.exception("Background worker job failed.")
            if once:
                raise
            time.sleep(settings.audio_extraction_worker_poll_seconds)
            continue

        if once:
            if not processed_job:
                logger.info("No pending audio extraction or presentation evaluation jobs were found.")
            return

        if not processed_job:
            time.sleep(settings.audio_extraction_worker_poll_seconds)


def _process_next_job(*, prioritize_audio: bool) -> tuple[bool, bool]:
    if prioritize_audio:
        if process_next_pending_audio_extraction():
            return True, False
        if process_next_pending_application_drive_evaluation():
            return True, True
        return False, True

    if process_next_pending_application_drive_evaluation():
        return True, True
    if process_next_pending_audio_extraction():
        return True, False
    return False, False


if __name__ == "__main__":
    main()
