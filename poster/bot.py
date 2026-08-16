"""Telegram approval bot + scheduler. The only always-on piece.

Runs on the free GCP e2-micro. It is deliberately dumb: it renders nothing, writes no
content, and calls no model. It pulls the repo, asks you to approve the next post 24h
ahead, and publishes what you approved.

Approval semantics (see the plan):
  Approve      -> publish at the slot, 24h later.
  Reject       -> skip the slot, advance to the next item OF THE SAME card_type.
  No response  -> skip the slot, re-ask the SAME item next cycle.

Nothing ever posts unreviewed. A slipped slot is a non-event; unreviewed content is not.
"""
from __future__ import annotations

import logging
import os
from datetime import timedelta

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, Update
from telegram.ext import Application, CallbackQueryHandler, ContextTypes

import publish as pub
from postqueue import db, next_post, set_status, sync_content

POST_EVERY = timedelta(days=2)
LEAD_TIME = timedelta(hours=24)

log = logging.getLogger("stillwaters")


# --- jobs ----------------------------------------------------------------------------

async def ask(context: ContextTypes.DEFAULT_TYPE) -> None:
    conn = db()
    sync_content(conn)
    post = next_post(conn)
    if post is None:
        await context.bot.send_message(CHAT_ID, "Queue is empty — time for a studio session.")
        return

    urls = pub.slide_urls(post["id"], BASE_URL)
    await context.bot.send_media_group(CHAT_ID, [InputMediaPhoto(u) for u in urls])
    await context.bot.send_message(
        CHAT_ID,
        f"*{post['id']}* ({post['card_type']}) — posts in 24h\n\n{post['caption']}",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Approve", callback_data=f"ok:{post['id']}"),
            InlineKeyboardButton("Reject", callback_data=f"no:{post['id']}"),
        ]]),
    )
    set_status(conn, post["id"], "asked")
    context.job_queue.run_once(expire, LEAD_TIME.total_seconds(), data=post["id"], name=post["id"])


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    verdict, post_id = query.data.split(":", 1)
    conn = db()

    if verdict == "no":
        set_status(conn, post_id, "rejected")
        await query.edit_message_text(f"{post_id} rejected — slot skipped, next one is same type.")
        return

    set_status(conn, post_id, "approved")
    await query.edit_message_text(f"{post_id} approved — publishing in 24h.")
    for job in context.job_queue.get_jobs_by_name(post_id):
        job.schedule_removal()
    context.job_queue.run_once(publish_job, LEAD_TIME.total_seconds(), data=post_id)


async def expire(context: ContextTypes.DEFAULT_TYPE) -> None:
    """No response inside the window. Skip the slot but keep the item at the front."""
    post_id = context.job.data
    conn = db()
    row = conn.execute("SELECT status FROM posts WHERE id=?", (post_id,)).fetchone()
    if row and row["status"] == "asked":
        set_status(conn, post_id, "pending")
        await context.bot.send_message(CHAT_ID, f"No answer on {post_id} — skipped, will re-ask.")


async def publish_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    post_id = context.job.data
    conn = db()
    row = conn.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
    try:
        media_id = pub.publish(post_id, row["caption"], IG_USER_ID, IG_TOKEN, BASE_URL)
    except pub.PublishError as exc:
        set_status(conn, post_id, "pending")
        await context.bot.send_message(CHAT_ID, f"{post_id} FAILED: {exc}")
        return
    set_status(conn, post_id, "posted")
    await context.bot.send_message(CHAT_ID, f"{post_id} posted ({media_id}).")


# --- entrypoint ----------------------------------------------------------------------

def env(name: str) -> str:
    try:
        return os.environ[name]
    except KeyError as exc:
        raise SystemExit(f"missing env var {name}. See README.md") from exc


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    CHAT_ID = env("TELEGRAM_CHAT_ID")
    BASE_URL = env("PAGES_BASE_URL")
    IG_USER_ID = env("IG_USER_ID")
    IG_TOKEN = env("IG_ACCESS_TOKEN")

    app = Application.builder().token(env("TELEGRAM_BOT_TOKEN")).build()
    app.add_handler(CallbackQueryHandler(on_button))
    app.job_queue.run_repeating(ask, POST_EVERY.total_seconds(), first=10)
    log.info("still waters poster up — asking every %s", POST_EVERY)
    app.run_polling()
