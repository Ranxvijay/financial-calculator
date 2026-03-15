"""
generate_content_drafts.py

Takes raw text input and uses the Groq API to generate 4 content drafts:
  - Twitter/X thread
  - LinkedIn post
  - Newsletter section
  - YouTube script outline

Returns a dict with those 4 keys.
"""

import json
import os
import sys

from groq import Groq
from dotenv import load_dotenv

load_dotenv()

PROMPT_TEMPLATE = """You are a content repurposing assistant. Given the raw input below, generate 4 distinct content drafts optimized for each platform.

Return ONLY valid JSON with exactly these keys (no markdown, no explanation, just raw JSON):

{{
  "twitter_thread": ["tweet 1", "tweet 2", ...],
  "linkedin_post": "full linkedin post text",
  "newsletter_section": "full newsletter section text",
  "youtube_outline": "full youtube script outline text"
}}

Guidelines:
- twitter_thread: 8–12 tweets, each ≤280 characters, numbered (1/, 2/, etc.), hook on the first tweet
- linkedin_post: 150–300 words, professional yet approachable tone, short paragraphs, end with a question or CTA
- newsletter_section: 200–350 words, conversational tone, include a subheading, end with a key takeaway
- youtube_outline: structured with Intro (hook + what viewer will learn), 3–5 main sections with talking points, and a CTA/Outro

Raw input:
{text}"""


def generate_content_drafts(raw_text: str) -> dict:
    """
    Call Groq API with raw_text and return a dict of 4 content drafts.
    Raises ValueError if the API response cannot be parsed as JSON.
    """
    client = Groq(api_key=os.environ["GROQ_API_KEY"])

    prompt = PROMPT_TEMPLATE.format(text=raw_text.strip())

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        max_tokens=4096,
    )

    response_text = response.choices[0].message.content.strip()

    # Strip markdown code fences if present
    if response_text.startswith("```"):
        lines = response_text.splitlines()
        response_text = "\n".join(lines[1:-1]) if lines[-1] == "```" else "\n".join(lines[1:])

    try:
        drafts = json.loads(response_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Groq returned non-JSON response: {e}\n\nRaw response:\n{response_text}")

    required_keys = {"twitter_thread", "linkedin_post", "newsletter_section", "youtube_outline"}
    missing = required_keys - drafts.keys()
    if missing:
        raise ValueError(f"Groq response missing keys: {missing}")

    return drafts


if __name__ == "__main__":
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
    else:
        print("Paste your raw input (Ctrl+D when done):")
        text = sys.stdin.read()

    drafts = generate_content_drafts(text)
    print(json.dumps(drafts, indent=2))
