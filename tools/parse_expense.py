"""
parse_expense.py

Parses expense data from plain text or a receipt image using the Groq API.
Returns a structured dict: {date, vendor, category, amount, currency, note}

Usage (CLI):
    python tools/parse_expense.py "250 lunch at Taj"
    python tools/parse_expense.py --image /path/to/receipt.jpg

Required .env vars:
    GROQ_API_KEY
"""

import argparse
import base64
import json
import os
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

CATEGORIES = [
    "Food & Dining",
    "Transport",
    "Shopping",
    "Entertainment",
    "Health",
    "Travel",
    "Utilities",
    "Other",
]

_TEXT_PROMPT = """Extract expense details from the message below and return ONLY valid JSON with these exact keys:

{{
  "date": "YYYY-MM-DD",
  "vendor": "merchant or payee name",
  "category": "one of: Food & Dining, Transport, Shopping, Entertainment, Health, Travel, Utilities, Other",
  "amount": 123.45,
  "currency": "INR",
  "note": "one-line description of the purchase"
}}

Rules:
- amount must be a plain number (no currency symbols, no commas)
- currency: detect from message; default to INR if not mentioned
- date: use today ({today}) if not mentioned
- vendor: infer from context (e.g. "uber" → "Uber", "zomato" → "Zomato")
- category: choose the single most relevant category

Message: {text}"""

_IMAGE_PROMPT = """This is a receipt. Extract the expense details and return ONLY valid JSON:

{{
  "date": "YYYY-MM-DD",
  "vendor": "merchant name from the receipt",
  "category": "one of: Food & Dining, Transport, Shopping, Entertainment, Health, Travel, Utilities, Other",
  "amount": 123.45,
  "currency": "INR",
  "note": "brief description of the purchase"
}}

- amount: the final total paid (number only, no symbols or commas)
- currency: detect from receipt; default to INR if unclear
- date: read from the receipt; use today ({today}) if not visible
- vendor: the store or merchant name printed on the receipt"""


def parse_expense_text(text: str) -> dict:
    """Parse a plain-text expense message. Returns structured expense dict."""
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    today = date.today().isoformat()

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": _TEXT_PROMPT.format(text=text.strip(), today=today)}],
        temperature=0.1,
        max_tokens=512,
    )
    return _parse_response(response.choices[0].message.content)


def parse_expense_image(image_bytes: bytes, mime_type: str = "image/jpeg") -> dict:
    """Parse a receipt image (raw bytes). Returns structured expense dict."""
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    today = date.today().isoformat()
    b64 = base64.b64encode(image_bytes).decode("utf-8")

    response = client.chat.completions.create(
        model="llama-3.2-11b-vision-preview",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                    },
                    {
                        "type": "text",
                        "text": _IMAGE_PROMPT.format(today=today),
                    },
                ],
            }
        ],
        temperature=0.1,
        max_tokens=512,
    )
    return _parse_response(response.choices[0].message.content)


def _parse_response(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        raw = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"Could not parse expense JSON: {e}\nRaw response:\n{raw}")

    required = {"date", "vendor", "category", "amount", "currency"}
    missing = required - data.keys()
    if missing:
        raise ValueError(f"Groq response missing required fields: {missing}")

    # Coerce amount to float
    try:
        data["amount"] = float(str(data["amount"]).replace(",", ""))
    except (ValueError, TypeError):
        raise ValueError(f"Invalid amount value: {data['amount']!r}")

    # Normalize category
    if data["category"] not in CATEGORIES:
        data["category"] = "Other"

    data.setdefault("note", "")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Parse an expense from text or image.")
    parser.add_argument("text", nargs="*", help="Expense description (text mode)")
    parser.add_argument("--image", help="Path to a receipt image file")
    args = parser.parse_args()

    if args.image:
        image_path = Path(args.image)
        if not image_path.exists():
            print(f"Error: file not found: {args.image}", file=sys.stderr)
            sys.exit(1)
        mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
        result = parse_expense_image(image_path.read_bytes(), mime)
    elif args.text:
        result = parse_expense_text(" ".join(args.text))
    else:
        print("Paste your expense description (Ctrl+D when done):")
        result = parse_expense_text(sys.stdin.read())

    print(json.dumps(result, indent=2))
