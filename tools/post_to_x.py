"""
Post single tweet to X via Buffer GraphQL API.
Generates content via Groq, posts to @LifeAlgorithms.

Required env vars:
    BUFFER_ACCESS_TOKEN  — from Buffer Settings → API
"""

import os
import sys
import json
import logging
import requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent))
from generate_x_post import generate_tweet
from schedule_drafts import get_draft_for_slot, mark_draft_sent

LOG_FILE = Path(__file__).parent.parent / ".tmp" / "x_posts.log"
LOG_FILE.parent.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler(LOG_FILE), logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

BUFFER_API = "https://api.buffer.com/graphql"
BUFFER_CHANNEL_ID = "6768b6124697c1deff890624"  # @LifeAlgorithms on X


def get_headers():
    token = os.environ.get("BUFFER_ACCESS_TOKEN")
    if not token:
        logger.error("BUFFER_ACCESS_TOKEN not set in .env")
        sys.exit(1)
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def post_via_buffer(tweet_text: str, dry_run: bool = False) -> dict:
    if dry_run:
        logger.info(f"[DRY RUN] Would post:\n{tweet_text}")
        return {"post_id": "dry_run", "status": "dry_run", "text": tweet_text, "posted_at": datetime.now().isoformat()}

    mutation = """
    mutation CreatePost($channelId: ChannelId!, $text: String!) {
      createPost(input: {
        channelId: $channelId, text: $text,
        schedulingType: automatic, mode: shareNow
      }) {
        ... on PostActionSuccess { post { id status text } }
        ... on InvalidInputError { message }
        ... on LimitReachedError { message }
        ... on UnexpectedError { message }
        ... on RestProxyError { message }
      }
    }
    """
    response = requests.post(
        BUFFER_API,
        json={"query": mutation, "variables": {"channelId": BUFFER_CHANNEL_ID, "text": tweet_text}},
        headers=get_headers(),
        timeout=15,
    )
    data = response.json()
    if "errors" in data:
        raise RuntimeError(f"Buffer API error: {data['errors']}")
    payload = data["data"]["createPost"]
    if "message" in payload:
        raise RuntimeError(f"Buffer post failed: {payload['message']}")
    post = payload["post"]
    return {"post_id": post["id"], "status": post["status"], "text": post["text"], "posted_at": datetime.now().isoformat()}


def save_post_record(record: dict):
    history = Path(__file__).parent.parent / ".tmp" / "x_post_history.jsonl"
    with open(history, "a") as f:
        f.write(json.dumps(record) + "\n")


def run(hour: int = None, pillar: str = None, dry_run: bool = False):
    if hour is None:
        hour = datetime.now().hour

    logger.info(f"Starting X post pipeline — slot: {hour}:00")

    # Use pre-approved draft if one exists, otherwise generate live
    draft = get_draft_for_slot(hour)
    if draft:
        logger.info(f"Using pre-approved draft [{draft['pillar']}]: {draft['tweet'][:60]}...")
        content = {"tweet": draft["tweet"], "pillar": draft["pillar"]}
    else:
        content = generate_tweet(hour=hour, pillar=pillar, dry_run=dry_run)
        logger.info(f"Generated [{content['pillar']}] ({len(content['tweet'])} chars): {content['tweet']}")

    result = post_via_buffer(content["tweet"], dry_run=dry_run)
    result["pillar"] = content["pillar"]
    result["slot_hour"] = hour
    save_post_record(result)
    if draft:
        mark_draft_sent(hour)

    if not dry_run:
        logger.info("Done — tweet is live on X")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--hour", type=int, choices=[7, 9, 12])
    parser.add_argument("--pillar", choices=["Mind", "Work", "Wealth", "Life"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = run(hour=args.hour, pillar=args.pillar, dry_run=args.dry_run)
    print(f"\nResult: {json.dumps(result, indent=2)}")
