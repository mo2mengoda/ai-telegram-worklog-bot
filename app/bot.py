"""Telegram bot: technicians send a short note, the bot saves a structured record.

Commands:
  /history <text>   jobs matching a client or equipment (last 365 days)
  /close <id>       mark a job as closed
  /export           CSV of all records (opens in Excel)
  /summary          this week's summary (also sent automatically every Monday)
"""
import datetime as dt, logging, os
from telegram import Update, InputFile
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from .extractor import extract
from .storage import Store, weekly_summary

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
ALLOWED = {int(x) for x in os.environ.get("ALLOWED_USER_IDS", "").split(",") if x.strip()}
GROUP_ID = int(os.environ["SUMMARY_CHAT_ID"]) if os.environ.get("SUMMARY_CHAT_ID") else None
store = Store(os.environ.get("DB_PATH", "data/worklog.db"))

def allowed(update: Update) -> bool:
    return not ALLOWED or (update.effective_user and update.effective_user.id in ALLOWED)

def fmt(r) -> str:
    return (f"#{r['id']} {r['created_at'][:10]} | {r['client']} / {r['equipment']}\n"
            f"Issue: {r['issue']}\nAction: {r['action']}\nStatus: {r['status']}")

async def on_note(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update): return
    rec = extract(update.message.text)
    rid = store.add(rec, author=update.effective_user.full_name)
    parts = ", ".join(rec.parts) or "-"
    await update.message.reply_text(
        f"Saved #{rid}\nClient: {rec.client}\nEquipment: {rec.equipment}\nIssue: {rec.issue}\n"
        f"Action: {rec.action}\nParts: {parts}\nStatus: {rec.status}")

async def history(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update): return
    text = " ".join(ctx.args)
    if not text:
        return await update.message.reply_text("Usage: /history <client or equipment>")
    rows = store.search(text, since=dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=365))
    await update.message.reply_text("\n\n".join(fmt(r) for r in rows[:15]) or "Nothing found.")

async def close(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update): return
    ok = ctx.args and ctx.args[0].isdigit() and store.close(int(ctx.args[0]))
    await update.message.reply_text("Closed." if ok else "Usage: /close <id>")

async def export(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update): return
    await update.message.reply_document(InputFile(store.export_csv(), filename="worklog.csv"))

def _week():
    end = dt.datetime.now(dt.timezone.utc); return end - dt.timedelta(days=7), end

async def summary(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update): return
    await update.message.reply_text(weekly_summary(store.between(*_week())))

async def weekly_job(ctx: ContextTypes.DEFAULT_TYPE):
    if GROUP_ID:
        await ctx.bot.send_message(GROUP_ID, weekly_summary(store.between(*_week())))

def main():
    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    app.add_handler(CommandHandler("history", history)); app.add_handler(CommandHandler("close", close))
    app.add_handler(CommandHandler("export", export)); app.add_handler(CommandHandler("summary", summary))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_note))
    app.job_queue.run_daily(weekly_job, time=dt.time(7, 0), days=(1,))   # Mondays 07:00 UTC
    app.run_polling()

if __name__ == "__main__":
    main()
