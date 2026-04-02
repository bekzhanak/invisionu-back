from __future__ import annotations

import argparse
import logging
import time

from app.core.config import settings
from app.services.audio_extraction_service import process_next_pending_audio_extraction

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the application audio extraction worker.")
    parser.add_argument("--once", action="store_true", help="Process at most one pending extraction job and exit.")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    run_worker(once=args.once)


def run_worker(*, once: bool = False) -> None:
    while True:
        try:
            processed_job = process_next_pending_audio_extraction()
        except Exception:
            logger.exception("Audio extraction job failed.")
            if once:
                raise
            time.sleep(settings.audio_extraction_worker_poll_seconds)
            continue

        if once:
            if not processed_job:
                logger.info("No pending audio extraction jobs were found.")
            return

        if not processed_job:
            time.sleep(settings.audio_extraction_worker_poll_seconds)


if __name__ == "__main__":
    main()
