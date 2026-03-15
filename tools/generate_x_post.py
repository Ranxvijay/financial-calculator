"""
Generate single tweet content for Life Algorithms X account using Groq.
Style: Dan Koe / Naval — sharp, personal, no fluff. Single post, max 200 chars, no line breaks.
Pillars: Mind, Work, Wealth, Life
"""

import os
import random
from datetime import datetime
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

PILLAR_PROMPTS = {
    "Mind": [
        "A counterintuitive truth about focus or attention that most people have backwards.",
        "Something uncomfortable about how people think that most won't admit.",
        "A specific mental shift that actually changes how you operate — not generic advice.",
        "The real reason most people can't think clearly in modern life.",
        "What clarity actually feels like vs. what people confuse it with.",
    ],
    "Work": [
        "A hard truth about building something on your own that no one talks about.",
        "The difference between being busy and actually doing meaningful work.",
        "Why most people stay in work they hate — the real reason, not the obvious one.",
        "Something real about discipline and showing up that goes deeper than motivation.",
        "The leverage most people ignore when building income or a career.",
    ],
    "Wealth": [
        "A money insight that contradicts what most people were taught growing up.",
        "Why financial freedom is harder than people think — the honest version.",
        "The psychology behind why most people stay broke even when they earn more.",
        "Something counterintuitive about risk, security, and the 'safe' path.",
        "What building your first online income actually teaches you about yourself.",
    ],
    "Life": [
        "An honest observation about what people optimize for vs. what actually matters.",
        "A lesson that took years to learn but could've saved a lot of wasted time.",
        "The social cost of self-improvement nobody warns you about.",
        "What changes when you stop consuming advice and start running experiments on your own life.",
        "The gap between the life people say they want and the choices they actually make.",
    ],
}

SLOT_PILLARS = {7: "Mind", 9: "Work", 12: "Wealth"}


def get_pillar_for_slot(hour: int) -> str:
    base = SLOT_PILLARS.get(hour, "Life")
    if datetime.now().timetuple().tm_yday % 4 == 0:
        return "Life"
    return base


def generate_tweet(hour: int = None, pillar: str = None, dry_run: bool = False) -> dict:
    if dry_run:
        return {
            "tweet": "Most people don't have a productivity problem. They have a clarity problem. When you know what you're building and why, distractions stop being tempting.",
            "pillar": "Mind",
            "hook": "test",
        }

    if pillar is None:
        pillar = get_pillar_for_slot(hour if hour is not None else datetime.now().hour)

    chosen_prompt = random.choice(PILLAR_PROMPTS[pillar])

    client = Groq(api_key=os.environ["GROQ_API_KEY"])

    system_message = """You write for Ranvijay's X account @LifeAlgorithms about self-improvement, mindset, work, and life.

Style: Dan Koe meets Naval — sharp, real, a little uncomfortable, genuinely useful.
Voice: First person. Like a smart friend sharing something they actually figured out. Not a life coach.

STRICT RULES:
- Single tweet. Max 190 characters. Count carefully.
- No line breaks. One continuous sentence or two short ones joined naturally.
- No hashtags. No emojis. No quotes around the tweet.
- Start with the insight — not "I think" or "The truth is"
- Specific beats vague. One sharp idea is better than three vague ones.
- Output ONLY the tweet text. Nothing else."""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system_message},
            {"role": "user", "content": chosen_prompt},
        ],
        temperature=0.9,
        max_tokens=100,
    )

    tweet = response.choices[0].message.content.strip().strip('"').strip("'")

    # Strip any AI preamble
    for prefix in ["Here's a tweet:", "Tweet:", "Here is", "Sure,"]:
        if tweet.lower().startswith(prefix.lower()):
            tweet = tweet[len(prefix):].strip()

    # Remove any line breaks
    tweet = " ".join(tweet.splitlines()).strip()

    # Hard cap at 200 chars
    if len(tweet) > 200:
        tweet = tweet[:197] + "..."

    return {"tweet": tweet, "pillar": pillar, "hook": chosen_prompt}


# Alias for thread-compatible callers
def generate_thread(hour: int = None, pillar: str = None, dry_run: bool = False) -> dict:
    result = generate_tweet(hour=hour, pillar=pillar, dry_run=dry_run)
    return {"tweets": [result["tweet"]], "pillar": result["pillar"], "hook": result["hook"]}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--hour", type=int, choices=[7, 9, 12])
    parser.add_argument("--pillar", choices=["Mind", "Work", "Wealth", "Life"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = generate_tweet(hour=args.hour, pillar=args.pillar, dry_run=args.dry_run)
    print(f"\nPillar: {result['pillar']}")
    print(f"\n{result['tweet']}\n")
    print(f"({len(result['tweet'])} chars)")
