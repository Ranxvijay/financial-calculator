# Expense Tracker Workflow

## Objective
Capture any expense—via a Telegram text message or a photo of a receipt—parse it with AI, and log it to a professional color-coded Google Sheet. The sheet includes a live Dashboard with monthly totals and per-category breakdowns.

## Inputs
| Input | How to provide |
|-------|---------------|
| Text expense | `/expense <description>` in Telegram |
| Receipt photo | Send a photo directly to the bot |

## Tools Used
| Script | Role |
|--------|------|
| `tools/telegram_bot.py` | Entry point; routes text and photo messages |
| `tools/parse_expense.py` | Calls Groq API to extract structured expense data |
| `tools/google_sheets_expense.py` | Finds/creates the spreadsheet and appends formatted rows |

## Output
- A new row in the **💳 Expenses** tab of the **💰 Expense Tracker** Google Sheet
- The **📊 Dashboard** tab auto-updates via SUMIF formulas — no extra work needed
- Bot replies with a summary card + direct link to the sheet

---

## Setup (One-Time)

### 1. Environment Variables
Add to `.env`:
```
TELEGRAM_BOT_TOKEN=your_bot_token
GROQ_API_KEY=your_groq_key
```
The bot needs no new keys beyond what the content drafts workflow already uses.

### 2. Google OAuth Re-Authentication
The expense tracker needs `spreadsheets` scope in addition to `drive`. On first run you will be prompted to re-authenticate Google once:

```bash
# Delete the old token to force a fresh auth prompt
rm token.json

# Run the bot — a browser window will open for Google sign-in
python tools/telegram_bot.py
```

Grant both **Google Docs** and **Google Sheets** permissions when prompted. The new `token.json` covers all workflows going forward.

### 3. First Expense (Auto-Setup)
The first time you log an expense, `google_sheets_expense.py` will:
1. Create the **💰 Expense Tracker** spreadsheet in your Google Drive
2. Set up both tabs with all formatting
3. Save the spreadsheet ID to `.expense_config.json` at the project root

Subsequent runs reuse the same sheet automatically.

---

## Expense Parsing Rules

### Text format (flexible — Groq figures it out)
```
/expense 250 lunch at Taj
/expense ₹649 Netflix subscription Entertainment
/expense Uber 180 airport transport
/expense coffee Costa 95
```

### Categories (auto-detected)
| Category | Example keywords |
|----------|-----------------|
| Food & Dining | lunch, dinner, café, zomato, swiggy |
| Transport | uber, ola, metro, fuel, parking |
| Shopping | amazon, flipkart, clothes, groceries |
| Entertainment | netflix, movie, spotify, concert |
| Health | pharmacy, doctor, gym, medicine |
| Travel | hotel, flight, airbnb, trip |
| Utilities | electricity, wifi, gas, rent |
| Other | anything that doesn't fit |

### Receipt photos
Send any photo of a bill/receipt directly to the bot. Groq Vision (`llama-3.2-11b-vision-preview`) reads the merchant name, total amount, and date. Works best with:
- Clear, well-lit photos
- Printed receipts (not handwritten)
- The full receipt in frame

---

## Google Sheet Design

### 💳 Expenses Tab
| Column | Content |
|--------|---------|
| A — Date | YYYY-MM-DD |
| B — Vendor | Merchant name |
| C — Category | Color-coded chip (see palette below) |
| D — Amount | Right-aligned, `#,##0.00` format |
| E — Currency | INR / USD / etc. |
| F — Note | AI-generated description |
| G — Month | YYYY-MM (used by Dashboard formulas) |
| H — Logged At | UTC timestamp |

**Color palette:**
- Header: `#0D1B2A` (deep navy) with white bold text
- Alternating rows: white / `#F1F7FF` (pale blue)
- Category chips: each category has a distinct text + background color

| Category | Text | Background |
|----------|------|-----------|
| Food & Dining | `#BC2A20` | `#FCE8E6` |
| Transport | `#1565C0` | `#E3F2FD` |
| Shopping | `#6A1B9A` | `#F3E5F5` |
| Entertainment | `#E65100` | `#FFF8E1` |
| Health | `#2E7D32` | `#E8F5E9` |
| Travel | `#00695C` | `#E0F7FA` |
| Utilities | `#455A64` | `#ECEFF1` |
| Other | `#616161` | `#F5F5F5` |

### 📊 Dashboard Tab
- **THIS MONTH** section: total spent, # of transactions, average per transaction
- **SPENDING BY CATEGORY** table: this month vs all-time totals per category
- All values driven by live SUMIF / SUMPRODUCT formulas — always up to date

---

## Error Handling

| Error | What happens |
|-------|-------------|
| Groq can't parse the text | Bot replies with the error and a usage example |
| Receipt photo is too blurry | Bot suggests using `/expense` text mode instead |
| Google auth expired | Bot returns an auth error; delete `token.json` and restart |
| Duplicate spreadsheet | Spreadsheet ID cached in `.expense_config.json`; no duplicates created |

---

## Running the Bot

```bash
python tools/telegram_bot.py
```

The bot handles all three workflows in one process:
- Content drafts (plain text)
- Expense text (`/expense`)
- Receipt photos (any photo message)

Send `/help` in Telegram to see the command reference.

---

## Edge Cases & Notes

- **Currency**: Defaults to INR. If your expense is in another currency, include it in the message: `/expense $15 lunch USD`
- **Date**: Defaults to today. If logging a past expense: `/expense 250 dinner yesterday` or `/expense 2026-03-01 250 dinner at Taj`
- **Amount parsing**: Commas and currency symbols are stripped automatically (₹1,299 → 1299)
- **Re-formatting**: The spreadsheet header and conditional formatting are applied once at creation. New rows get alternating row colors on each append.
