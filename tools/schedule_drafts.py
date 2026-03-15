"""
Pre-generate tomorrow's scheduled posts for review before they go live.
Saves drafts to .tmp/scheduled_drafts.json — edit them directly if needed.
Scheduler reads from this file first; if no draft exists for a slot, it generates live.

Usage:
    python tools/schedule_drafts.py              # generate tomorrow's 3 drafts
    python tools/schedule_drafts.py --show       # show current drafts
    python tools/schedule_drafts.py --clear      # clear all drafts
"""

import sys
import json
import argparse
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from generate_x_post import generate_tweet

DRAFTS_FILE = Path(__file__).parent.parent / ".tmp" / "scheduled_drafts.json"
DRAFTS_FILE.parent.mkdir(exist_ok=True)

SLOTS = [
    {"hour": 7,  "time": "07:00", "pillar": "Mind"},
    {"hour": 9,  "time": "09:00", "pillar": "Work"},
    {"hour": 12, "time": "12:00", "pillar": "Wealth"},
]


def load_drafts() -> dict:
    if DRAFTS_FILE.exists():
        return json.loads(DRAFTS_FILE.read_text())
    return {}


def save_drafts(drafts: dict):
    DRAFTS_FILE.write_text(json.dumps(drafts, indent=2))


def get_draft_key(date_str: str, hour: int) -> str:
    return f"{date_str}_{hour:02d}"


def generate_drafts_for_tomorrow():
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    drafts = load_drafts()

    print(f"\nGenerating drafts for {tomorrow}...\n")

    for slot in SLOTS:
        key = get_draft_key(tomorrow, slot["hour"])
        content = generate_tweet(hour=slot["hour"], pillar=slot["pillar"])
        drafts[key] = {
            "date": tomorrow,
            "slot_hour": slot["hour"],
            "scheduled_time": f"{tomorrow} {slot['time']}",
            "pillar": content["pillar"],
            "tweet": content["tweet"],
            "status": "pending",
            "generated_at": datetime.now().isoformat(),
        }
        print(f"  [{slot['time']}] {slot['pillar']}")
        print(f"  → {content['tweet']}")
        print(f"  ({len(content['tweet'])} chars)\n")

    save_drafts(drafts)
    print(f"Saved to {DRAFTS_FILE}")
    print("\nTo edit: open .tmp/scheduled_drafts.json and change the 'tweet' field.")
    print("To clear all drafts: python tools/schedule_drafts.py --clear")


def show_drafts():
    drafts = load_drafts()
    pending = {k: v for k, v in drafts.items() if v.get("status") == "pending"}

    if not pending:
        print("No pending drafts.")
        return

    print(f"\n{'─'*60}")
    print("PENDING DRAFTS")
    print(f"{'─'*60}")
    for key, d in sorted(pending.items()):
        print(f"\n[{d['scheduled_time']}] {d['pillar']}")
        print(f"  {d['tweet']}")
        print(f"  ({len(d['tweet'])} chars)")
    print(f"\n{'─'*60}")


def get_draft_for_slot(hour: int, date_str: str = None) -> dict | None:
    """Called by scheduler — returns pending draft for the given slot if one exists."""
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
    drafts = load_drafts()
    key = get_draft_key(date_str, hour)
    draft = drafts.get(key)
    if draft and draft.get("status") == "pending":
        return draft
    return None


def mark_draft_sent(hour: int, date_str: str = None):
    """Called by scheduler after posting — marks draft as sent."""
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
    drafts = load_drafts()
    key = get_draft_key(date_str, hour)
    if key in drafts:
        drafts[key]["status"] = "sent"
        drafts[key]["sent_at"] = datetime.now().isoformat()
        save_drafts(drafts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Manage scheduled tweet drafts")
    parser.add_argument("--show", action="store_true", help="Show pending drafts")
    parser.add_argument("--clear", action="store_true", help="Clear all drafts")
    args = parser.parse_args()

    if args.show:
        show_drafts()
    elif args.clear:
        save_drafts({})
        print("All drafts cleared.")
    else:
        generate_drafts_for_tomorrow()
