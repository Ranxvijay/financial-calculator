"""
google_docs_writer.py

Creates a new Google Doc containing all 4 content drafts and returns its URL.

Authentication:
  - Reads credentials.json from the project root on first run
  - Saves token.json after browser-based OAuth consent
  - Subsequent runs reuse token.json automatically
"""

import os
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
]

PROJECT_ROOT = Path(__file__).parent.parent
CREDENTIALS_FILE = PROJECT_ROOT / "credentials.json"
TOKEN_FILE = PROJECT_ROOT / "token.json"


def _get_credentials() -> Credentials:
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"credentials.json not found at {CREDENTIALS_FILE}. "
                    "See workflows/content_drafts.md for Google OAuth setup instructions."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
    return creds


def _build_doc_body(raw_input: str, drafts: dict) -> list:
    """Build the Google Docs API requests list to populate the document."""
    today = date.today().isoformat()
    preview = " ".join(raw_input.split()[:8])

    sections = [
        ("Twitter/X Thread", _format_twitter(drafts["twitter_thread"])),
        ("LinkedIn Post", drafts["linkedin_post"]),
        ("Newsletter Section", drafts["newsletter_section"]),
        ("YouTube Script Outline", drafts["youtube_outline"]),
    ]

    # Build text content top-to-bottom, then create batch requests
    lines = []
    lines.append(f"Content Drafts — {today}\n")
    lines.append(f"Source: {preview}...\n\n")

    for title, body in sections:
        lines.append(f"{title}\n")
        lines.append(f"{body}\n\n")

    full_text = "".join(lines)

    requests = [{"insertText": {"location": {"index": 1}, "text": full_text}}]

    # Apply heading style to section titles
    index = 1
    # Skip the doc title line (first line) for heading — apply HEADING_1
    # We'll apply HEADING_2 to section titles by scanning positions
    # Simpler: just use HEADING_1 for the doc title and HEADING_2 for sections
    title_line = f"Content Drafts — {today}\n"
    requests.append({
        "updateParagraphStyle": {
            "range": {"startIndex": 1, "endIndex": 1 + len(title_line)},
            "paragraphStyle": {"namedStyleType": "HEADING_1"},
            "fields": "namedStyleType",
        }
    })

    # Find and style each section heading
    cursor = 1 + len(title_line) + len(f"Source: {preview}...\n\n")
    for title, body in sections:
        heading_end = cursor + len(title) + 1  # +1 for \n
        requests.append({
            "updateParagraphStyle": {
                "range": {"startIndex": cursor, "endIndex": heading_end},
                "paragraphStyle": {"namedStyleType": "HEADING_2"},
                "fields": "namedStyleType",
            }
        })
        cursor = heading_end + len(body) + 2  # +2 for \n\n

    return requests


def _format_twitter(tweets) -> str:
    if isinstance(tweets, list):
        return "\n".join(tweets)
    return str(tweets)


def write_to_google_doc(raw_input: str, drafts: dict) -> str:
    """
    Creates a new Google Doc with all 4 drafts and returns the doc URL.
    """
    creds = _get_credentials()
    docs_service = build("docs", "v1", credentials=creds)

    today = date.today().isoformat()
    preview = " ".join(raw_input.split()[:6])
    doc_title = f"Content Drafts — {today} — {preview}"

    # Create empty doc
    doc = docs_service.documents().create(body={"title": doc_title}).execute()
    doc_id = doc["documentId"]

    # Populate with content
    requests = _build_doc_body(raw_input, drafts)
    docs_service.documents().batchUpdate(
        documentId=doc_id, body={"requests": requests}
    ).execute()

    return f"https://docs.google.com/document/d/{doc_id}/edit"


if __name__ == "__main__":
    import json

    sample_drafts = {
        "twitter_thread": ["1/ This is a test tweet.", "2/ And another one."],
        "linkedin_post": "This is a LinkedIn post.",
        "newsletter_section": "This is a newsletter section.",
        "youtube_outline": "Intro\nSection 1\nOutro",
    }
    url = write_to_google_doc("Test raw input for debugging purposes", sample_drafts)
    print(f"Doc created: {url}")
