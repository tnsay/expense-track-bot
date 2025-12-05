
import os
import logging
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from datetime import datetime
import asyncio

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set in .env")

from db import init_db, add_expense, get_today_expenses, get_summary

# logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# initialize DB (creates table if missing)
init_db()

# helper - parse messages like: "food 120" or "coffee 30.5"
def parse_expense_text(text: str):
    text = text.strip()
    parts = text.split()
    if len(parts) < 2:
        return None
    # category can be multi-word, amount is last token
    amount_token = parts[-1]
    category = " ".join(parts[:-1])
    # validate amount
    try:
        amount = float(amount_token.replace(",", ""))
    except ValueError:
        return None
    return category.lower(), amount

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome to Expense Tracker Bot!\n\n"
        "Add an expense by typing:\n"
        "<category> <amount>\n"
        "Examples:\n"
        "food 120\n"
        "coffee 30.5\n\n"
        "Commands:\n"
        "/today - view today's expenses\n"
        "/summary - view total by category\n"
        "/help - show help"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)

async def add_expense_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    parsed = parse_expense_text(text)
    if not parsed:
        await update.message.reply_text("❗ Invalid format. Use: category amount\nExample: food 120")
        return

    category, amount = parsed
    # Use Ethiopian timezone idea (but we store date in server local). We will use local date.
    expense_date = datetime.now().strftime("%Y-%m-%d")

    # store in db (async wrapper)
    try:
        await add_expense(category, amount, expense_date)
        await update.message.reply_text(f"Added: {category} — {amount} birr ✅")
    except Exception as e:
        logger.exception("DB insert failed")
        await update.message.reply_text("❗ Failed to save expense. Contact admin.")

async def today_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    expense_date = datetime.now().strftime("%Y-%m-%d")
    try:
        rows = await get_today_expenses(expense_date)
    except Exception as e:
        logger.exception("Failed to fetch today expenses")
        await update.message.reply_text("❗ Failed to fetch today's expenses.")
        return

    if not rows:
        await update.message.reply_text("No expenses recorded today.")
        return

    total = 0
    lines = []
    for row in rows:
        # row is a DictRow from psycopg2 extras
        cat = row['category']
        amt = float(row['amount'])
        created = row['created_at'].strftime("%H:%M")
        total += amt
        lines.append(f"- {cat}: {amt} birr  ({created})")

    msg = "Today's expenses:\n" + "\n".join(lines) + f"\n\nTotal: {total} birr"
    await update.message.reply_text(msg)

async def summary_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        rows = await get_summary()
    except Exception as e:
        logger.exception("Failed to fetch summary")
        await update.message.reply_text("❗ Failed to fetch summary.")
        return

    if not rows:
        await update.message.reply_text("No expense data yet.")
        return

    total = 0
    lines = []
    for cat, amt in rows:
        amt_f = float(amt)
        total += amt_f
        lines.append(f"- {cat}: {amt_f} birr")

    msg = "Expense summary by category:\n" + "\n".join(lines) + f"\n\nTotal spent: {total} birr"
    await update.message.reply_text(msg)

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("today", today_cmd))
    app.add_handler(CommandHandler("summary", summary_cmd))

    # any non-command text = add expense
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, add_expense_handler))

    print("Bot started. Press Ctrl+C to stop.")
    app.run_polling()

if __name__ == "__main__":
    main()
