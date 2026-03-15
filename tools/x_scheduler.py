"""
Scheduler for Life Algorithms X posts.
Posts at 7am, 9am, and 12pm daily using the 'schedule' library.

Run this as a persistent background process:
    python tools/x_scheduler.py

Or with --dry-run to test without posting:
    python tools/x_scheduler.py --dry-run
"""

import sys
import time
import logging
import argparse
from pathlib import Path
from datetime import datetime

import schedule
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent))
from post_to_x import run as post_to_x

LOG_FILE = Path(__file__).parent.parent / ".tmp" / "x_scheduler.log"
LOG_FILE.parent.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def make_job(hour: int, dry_run: bool):
    """Factory to create a posting job for a given hour slot."""
    def job():
        logger.info(f"=== Scheduled job firing: {hour}:00 slot ===")
        try:
            result = post_to_x(hour=hour, dry_run=dry_run)
            logger.info(f"Job complete: {result.get('tweet_id', 'N/A')}")
        except Exception as e:
            logger.error(f"Job failed at {hour}:00 — {e}", exc_info=True)
    return job


def setup_schedule(dry_run: bool = False):
    """Register all three daily posting jobs."""
    slots = [
        ("07:00", 7),
        ("09:00", 9),
        ("12:00", 12),
    ]

    for time_str, hour in slots:
        schedule.every().day.at(time_str).do(make_job(hour, dry_run))
        logger.info(f"Scheduled post at {time_str} ({['Mind','Body','Money','Tech'][slots.index((time_str, hour)) % 4]} pillar)")

    logger.info(f"Scheduler running — {'DRY RUN MODE' if dry_run else 'LIVE MODE'}")
    logger.info("Next jobs:")
    for job in schedule.jobs:
        logger.info(f"  → {job.next_run}")


def run_scheduler(dry_run: bool = False):
    """Start the scheduler loop."""
    setup_schedule(dry_run=dry_run)

    logger.info("Entering schedule loop. Press Ctrl+C to stop.")
    try:
        while True:
            schedule.run_pending()
            time.sleep(30)  # Check every 30 seconds
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Life Algorithms X auto-poster scheduler")
    parser.add_argument("--dry-run", action="store_true", help="Run scheduler without actually posting")
    parser.add_argument("--post-now", choices=["7", "9", "12"], help="Fire a specific slot immediately (for testing)")
    args = parser.parse_args()

    if args.post_now:
        hour = int(args.post_now)
        logger.info(f"Manual trigger: posting slot {hour}:00")
        result = post_to_x(hour=hour, dry_run=args.dry_run)
        import json
        print(json.dumps(result, indent=2))
    else:
        run_scheduler(dry_run=args.dry_run)
