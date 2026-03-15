# Workflow: Content Drafts Generator

## Objective
Given any raw input (message, voice note transcript, idea dump, video transcript), automatically generate 4 content drafts — Twitter/X thread, LinkedIn post, newsletter section, and YouTube script outline — and deliver them as a new Google Doc.

## Trigger
Any text message sent to the Telegram bot.

## Required Inputs
- Raw text (any length, any format — messy is fine)

## Expected Outputs
- A new Google Doc titled `Content Drafts — {date} — {first 6 words of input}`
- The Doc contains 4 sections with formatted drafts
- The bot replies with the direct Google Doc URL

---

## Setup (One-Time)

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Create a Telegram bot
1. Open Telegram and message `@BotFather`
2. Send `/newbot` and follow the prompts
3. Copy the bot token into `.env` as `TELEGRAM_BOT_TOKEN`

### 3. Get your Anthropic API key
1. Go to [console.anthropic.com](https://console.anthropic.com)
2. Create an API key and add it to `.env` as `ANTHROPIC_API_KEY`

### 4. Set up Google OAuth (for Google Docs)
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project (or select an existing one)
3. Enable the **Google Docs API** and **Google Drive API**
   - APIs & Services → Enable APIs & Services → search and enable both
4. Create OAuth credentials:
   - APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client ID
   - Application type: **Desktop app**
   - Click Create → Download JSON → rename to `credentials.json`
5. Place `credentials.json` in the project root (same level as `CLAUDE.md`)
6. Add yourself as a test user (if the app is in test mode):
   - APIs & Services → OAuth consent screen → Test users → Add your Google account email

### 5. First run (browser auth)
```bash
python tools/telegram_bot.py
```
A browser window will open asking you to authorize access to Google Docs/Drive.
After consent, `token.json` is saved automatically. Future runs skip this step.

---

## Running the Bot

```bash
python tools/telegram_bot.py
```

Leave this running in a terminal. The bot uses long-polling (no server/webhook needed).

To stop: `Ctrl+C`

---

## Tools Used

| Tool | Purpose |
|------|---------|
| `tools/generate_content_drafts.py` | Calls Claude API to generate all 4 drafts in one request |
| `tools/google_docs_writer.py` | Authenticates with Google, creates a new Doc, writes all drafts |
| `tools/telegram_bot.py` | Entry point; handles incoming Telegram messages end-to-end |

---

## Data Flow

```
User sends message to Telegram bot
  → telegram_bot.py receives text
  → calls generate_content_drafts(text)
      → Claude API (claude-sonnet-4-6)
      → returns JSON: { twitter_thread, linkedin_post, newsletter_section, youtube_outline }
  → calls write_to_google_doc(raw_input, drafts)
      → Google OAuth (credentials.json / token.json)
      → creates new Google Doc with 4 sections
      → returns Doc URL
  → bot replies with URL
```

---

## Content Format Guidelines (embedded in Claude prompt)

| Format | Length | Key rules |
|--------|--------|-----------|
| Twitter/X thread | 8–12 tweets | Each ≤280 chars, numbered (1/, 2/...), hook on tweet 1 |
| LinkedIn post | 150–300 words | Professional tone, short paragraphs, ends with CTA or question |
| Newsletter section | 200–350 words | Conversational, includes subheading, ends with key takeaway |
| YouTube outline | Flexible | Intro (hook + promise) → 3–5 sections → CTA/Outro |

---

## Error Handling

| Failure | Behavior |
|---------|----------|
| Claude API error | Bot replies with error message; check `ANTHROPIC_API_KEY` in `.env` |
| Google auth error | `credentials.json` missing or expired — re-run setup step 4–5 |
| JSON parse error | Claude returned non-JSON — retry; if persistent, check prompt in `generate_content_drafts.py` |
| Telegram token error | Bot won't start — check `TELEGRAM_BOT_TOKEN` in `.env` |

---

## Known Limitations
- The bot processes one message at a time per user (no queue for concurrent requests)
- Google Docs created are owned by the OAuth-authenticated account
- Newly created Google Docs are private by default — share manually if needed
- token.json expires after ~1 hour of inactivity; the tool refreshes it automatically if a refresh token is present
