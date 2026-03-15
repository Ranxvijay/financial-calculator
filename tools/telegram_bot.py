"""
telegram_bot.py

Long-polling Telegram bot with two workflows:

  1. Content Drafts (existing)
     Any plain text message → generates 4 content drafts → Google Doc URL

  2. Expense Tracker (new)
     /expense <text>  → parse expense text → log to Google Sheets
     Send a photo     → parse as receipt   → log to Google Sheets

Usage:
    python tools/telegram_bot.py

Required .env vars:
    TELEGRAM_BOT_TOKEN   — from @BotFather
    GROQ_API_KEY         — from console.groq.com
    ANTHROPIC_API_KEY    — optional, for content drafts (currently uses Groq)
"""

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

sys.path.insert(0, str(Path(__file__).parent))

from generate_content_drafts import generate_content_drafts
from google_docs_writer import write_to_google_doc
from parse_expense import parse_expense_image, parse_expense_text
from google_sheets_expense import log_expense, refresh_dashboard

load_dotenv()

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ── Helpers ────────────────────────────────────────────────────────────────────

def _expense_summary(expense: dict) -> str:
    """Format a one-line expense summary for the Telegram reply."""
    return (
        f"📅 {expense['date']}\n"
        f"🏪 {expense['vendor']}\n"
        f"🏷 {expense['category']}\n"
        f"💵 {expense['currency']} {expense['amount']:,.2f}\n"
        f"📝 {expense.get('note', '—')}"
    )


# ── Handlers ───────────────────────────────────────────────────────────────────

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """All non-command text → content drafts pipeline."""
    raw_text = update.message.text.strip()
    if not raw_text:
        return

    logger.info(f"Content draft request from {update.effective_user.username}: {raw_text[:80]}...")
    await update.message.reply_text(
        "Got it! Generating your 4 content drafts… this usually takes 15–30 seconds."
    )

    try:
        drafts = generate_content_drafts(raw_text)
        doc_url = write_to_google_doc(raw_text, drafts)
        await update.message.reply_text(
            f"Done! Your drafts are ready:\n{doc_url}\n\n"
            "Includes: Twitter/X thread, LinkedIn post, Newsletter section, YouTube outline."
        )
        logger.info(f"Doc created: {doc_url}")
    except Exception as e:
        logger.error(f"Content draft error: {e}", exc_info=True)
        await update.message.reply_text(
            f"Something went wrong generating your drafts:\n{e}\n\nPlease try again."
        )


async def handle_expense_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/expense <text> → parse and log expense."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "Usage: /expense <description>\n\n"
            "Examples:\n"
            "  /expense 250 lunch at Taj\n"
            "  /expense ₹499 Uber to airport\n"
            "  /expense Netflix 649 INR Entertainment\n\n"
            "Or just send a photo of your receipt!"
        )
        return

    raw_text = " ".join(args)
    logger.info(f"Expense text from {update.effective_user.username}: {raw_text}")
    await update.message.reply_text("Parsing your expense… ⚡")

    try:
        expense = parse_expense_text(raw_text)
        sheet_url = log_expense(expense)
        await update.message.reply_text(
            f"✅ Expense logged!\n\n"
            f"{_expense_summary(expense)}\n\n"
            f"📊 View tracker: {sheet_url}"
        )
        logger.info(f"Expense logged: {expense}")
    except Exception as e:
        logger.error(f"Expense error: {e}", exc_info=True)
        await update.message.reply_text(
            f"Could not parse or log that expense:\n{e}\n\n"
            "Try: /expense 250 lunch at Taj"
        )


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Photo message → treat as receipt → parse and log expense."""
    logger.info(f"Receipt photo from {update.effective_user.username}")
    await update.message.reply_text("Got your receipt! Parsing it… 🧾")

    try:
        # Download the largest available photo size
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        image_bytes = await file.download_as_bytearray()

        expense = parse_expense_image(bytes(image_bytes), mime_type="image/jpeg")
        sheet_url = log_expense(expense)

        await update.message.reply_text(
            f"✅ Receipt logged!\n\n"
            f"{_expense_summary(expense)}\n\n"
            f"📊 View tracker: {sheet_url}"
        )
        logger.info(f"Receipt expense logged: {expense}")
    except Exception as e:
        logger.error(f"Receipt parsing error: {e}", exc_info=True)
        await update.message.reply_text(
            f"Couldn't read that receipt:\n{e}\n\n"
            "Try /expense <text> instead if the photo is unclear."
        )


async def handle_refresh(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/refresh — rebuild the Dashboard tab (charts, layout, drainers)."""
    await update.message.reply_text("Rebuilding your dashboard… ⚙️")
    try:
        url = refresh_dashboard()
        await update.message.reply_text(
            f"✅ Dashboard refreshed!\n\n"
            f"Charts, spending bars, and top drainers are all up to date.\n\n"
            f"📊 Open: {url}"
        )
    except Exception as e:
        logger.error(f"Dashboard refresh error: {e}", exc_info=True)
        await update.message.reply_text(f"Refresh failed:\n{e}")


async def handle_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/help command."""
    await update.message.reply_text(
        "🤖 *What I can do:*\n\n"
        "*Content Drafts*\n"
        "Send any text → I'll generate a Twitter thread, LinkedIn post, Newsletter section & YouTube outline in a Google Doc.\n\n"
        "*Expense Tracker*\n"
        "`/expense <description>` — log an expense by text\n"
        "Send a *photo* — log an expense from a receipt\n"
        "`/refresh` — rebuild the dashboard (charts + drainers)\n\n"
        "Examples:\n"
        "  `/expense 250 lunch at Taj`\n"
        "  `/expense ₹649 Netflix subscription`\n"
        "  _(or just take a photo of a receipt)_",
        parse_mode="Markdown",
    )


# ── Entry point ────────────────────────────────────────────────────────────────

def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise EnvironmentError("TELEGRAM_BOT_TOKEN is not set in .env")

    app = ApplicationBuilder().token(token).build()

    app.add_handler(CommandHandler("help",    handle_help))
    app.add_handler(CommandHandler("expense", handle_expense_command))
    app.add_handler(CommandHandler("refresh", handle_refresh))
    app.add_handler(MessageHandler(filters.PHOTO,                handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("Bot is running. Send /help to see available commands.")
    app.run_polling()


if __name__ == "__main__":
    main()
