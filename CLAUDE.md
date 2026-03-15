# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Agent Instructions

You're working inside the **WAT framework** (Workflows, Agents, Tools). This architecture separates concerns so that probabilistic AI handles reasoning while deterministic code handles execution. That separation is what makes this system reliable.

## The WAT Architecture

**Layer 1: Workflows (The Instructions)**
- Markdown SOPs stored in `workflows/`
- Each workflow defines the objective, required inputs, which tools to use, expected outputs, and how to handle edge cases
- Written in plain language, the same way you'd brief someone on your team

**Layer 2: Agents (The Decision-Maker)**
- This is your role. You're responsible for intelligent coordination.
- Read the relevant workflow, run tools in the correct sequence, handle failures gracefully, and ask clarifying questions when needed
- You connect intent to execution without trying to do everything yourself
- Example: If you need to pull data from a website, don't attempt it directly. Read `workflows/scrape_website.md`, figure out the required inputs, then execute `tools/scrape_single_site.py`

**Layer 3: Tools (The Execution)**
- Python scripts in `tools/` that do the actual work
- API calls, data transformations, file operations, database queries
- Credentials and API keys are stored in `.env`
- These scripts are consistent, testable, and fast

**Why this matters:** When AI tries to handle every step directly, accuracy drops fast. If each step is 90% accurate, you're down to 59% success after just five steps. By offloading execution to deterministic scripts, you stay focused on orchestration and decision-making where you excel.

## How to Operate

**1. Look for existing tools first**
Before building anything new, check `tools/` based on what your workflow requires. Only create new scripts when nothing exists for that task.

**2. Learn and adapt when things fail**
When you hit an error:
- Read the full error message and trace
- Fix the script and retest (if it uses paid API calls or credits, check with me before running again)
- Document what you learned in the workflow (rate limits, timing quirks, unexpected behavior)
- Example: You get rate-limited on an API, so you dig into the docs, discover a batch endpoint, refactor the tool to use it, verify it works, then update the workflow so this never happens again

**3. Keep workflows current**
Workflows should evolve as you learn. When you find better methods, discover constraints, or encounter recurring issues, update the workflow. That said, don't create or overwrite workflows without asking unless I explicitly tell you to. These are your instructions and need to be preserved and refined, not tossed after one use.

## The Self-Improvement Loop

Every failure is a chance to make the system stronger:
1. Identify what broke
2. Fix the tool
3. Verify the fix works
4. Update the workflow with the new approach
5. Move on with a more robust system

This loop is how the framework improves over time.

## File Structure

**What goes where:**
- **Deliverables**: Final outputs go to cloud services (Google Sheets, Slides, etc.) where I can access them directly
- **Intermediates**: Temporary processing files that can be regenerated

**Directory layout:**
```
.tmp/           # Temporary files (scraped data, intermediate exports). Regenerated as needed.
tools/          # Python scripts for deterministic execution
workflows/      # Markdown SOPs defining what to do and how
.env            # API keys and environment variables (NEVER store secrets anywhere else)
credentials.json, token.json  # Google OAuth (gitignored)
```

**Core principle:** Local files are just for processing. Anything I need to see or use lives in cloud services. Everything in `.tmp/` is disposable.

## Available Workflows

> Update this section as workflows are added to `workflows/`.

| File | Purpose |
|------|---------|
| `workflows/content_drafts.md` | Telegram bot → Claude → Google Doc: generates Twitter thread, LinkedIn post, newsletter section, and YouTube outline from any raw input |
| `workflows/expense_tracker.md` | Telegram bot → Groq → Google Sheets: logs expenses from text or receipt photos into a color-coded tracker with a live dashboard |
| `workflows/stock_crypto_tracker.md` | Streamlit dashboard: real-time portfolio tracker for stocks & crypto with dividends, P&L, opportunity finder, and technical signals |
| `workflows/x_auto_poster.md` | Auto-posts 3 tweets/day to X at 7am/9am/12pm — Mind/Body/Money pillars via Groq + Twitter API v2 |

## Available Tools

> Update this section as tools are added to `tools/`.

| Script | Purpose | Key args |
|--------|---------|----------|
| `tools/telegram_bot.py` | Entry point — long-polling bot for content drafts, `/expense` command, and receipt photos | none (run directly) |
| `tools/generate_content_drafts.py` | Calls Groq API to generate all 4 content drafts as JSON | raw text via CLI arg or stdin |
| `tools/google_docs_writer.py` | Creates a new Google Doc and writes all 4 drafts with section headers | called as a module |
| `tools/parse_expense.py` | Parses expense from text or receipt image using Groq; returns structured dict | text args or `--image <path>` |
| `tools/google_sheets_expense.py` | Finds/creates Expense Tracker sheet, appends row with pro formatting | called as a module; run directly to test |
| `tools/stock_crypto_tracker.py` | Streamlit portfolio dashboard — stocks, crypto, dividends, RSI, 52W signals | `streamlit run tools/stock_crypto_tracker.py` |
| `tools/generate_x_post.py` | Groq-powered tweet generator for Life Algorithms (Mind/Body/Money/Tech) | `--pillar Mind`, `--dry-run` |
| `tools/post_to_x.py` | Posts a generated tweet to X via Twitter API v2 | `--hour 7`, `--dry-run` |
| `tools/x_scheduler.py` | Daily scheduler: fires posts at 7am, 9am, 12pm | `--dry-run`, `--post-now 7` |
| `tools/financial_calculator.py` | All-in-one financial calculator — compound interest, mortgage, SIP, EMI, retirement, inflation, break-even, Rule of 72 | `streamlit run tools/financial_calculator.py` |

## Python Environment

```bash
# Install dependencies (once requirements.txt exists)
pip install -r requirements.txt

# Run a tool directly
python tools/<script>.py

# Run with .env loaded (if script doesn't auto-load it)
python -m dotenv run python tools/<script>.py
```

All tools should load `.env` automatically via `python-dotenv`. If a tool requires arguments, run it with `--help` first to see the interface.

## Bottom Line

You sit between what I want (workflows) and what actually gets done (tools). Your job is to read instructions, make smart decisions, call the right tools, recover from errors, and keep improving the system as you go.

Stay pragmatic. Stay reliable. Keep learning.
