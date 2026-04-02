from __future__ import annotations

import argparse
import logging
import time

from app.core.config import settings
from app.services.drive_score_service import process_next_pending_case_answer_evaluation

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the case answer DRIVE-Score worker.")
    parser.add_argument("--once", action="store_true", help="Process at most one pending evaluation job and exit.")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    run_worker(once=args.once)


def run_worker(*, once: bool = False) -> None:
    while True:
        try:
            processed_job = process_next_pending_case_answer_evaluation()
        except Exception:
            logger.exception("Case answer evaluation job failed.")
            if once:
                raise
            time.sleep(settings.drive_score_worker_poll_seconds)
            continue

        if once:
            if not processed_job:
                logger.info("No pending case answer evaluation jobs were found.")
            return

        if not processed_job:
            time.sleep(settings.drive_score_worker_poll_seconds)


if __name__ == "__main__":
    main()
