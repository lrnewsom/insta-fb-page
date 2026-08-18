"""Telegram approval bot + scheduler. The only always-on piece.

Runs on the free GCP e2-micro. It is deliberately dumb: it renders nothing, writes no
content, and calls no model. It pulls the repo, asks you to approve the next post 24h
ahead, and publishes what you approved.

Approval semantics (see the plan):
  Approve      -> publish at the slot, 24h later.
  Reject       -> skip the slot, advance to the next item OF THE SAME card_type.
  No response  -> skip the slot, re-ask the SAME item next cycle.

A publish that fails at any point lands in `failed` and stays there. It is never retried:
the last Graph API call is not reversible and its failures are ambiguous, so a retry risks
posting the same carousel twice. Recovering one is a human job.

Nothing ever posts unreviewed. A slipped slot is a non-event; unreviewed content is not.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
from datetime import timedelta

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, Update
from telegram.ext import Application, CallbackQueryHandler, ContextTypes

import publish as pub
from postqueue import approved_slots, db, next_post, require_db, sync_content, transition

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
    transition(conn, post["id"], post["status"], "asked")
    context.job_queue.run_once(expire, LEAD_TIME.total_seconds(), data=post["id"], name=post["id"])


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    verdict, post_id = query.data.split(":", 1)
    conn = db()

    # Only a post still awaiting an answer can be answered. A second tap, or a tap on an
    # old message after the window expired, finds nothing in 'asked' and is refused here —
    # this is the guard, not the button.
    wanted = "rejected" if verdict == "no" else "approved"
    # The slot goes on disk with the approval. The job below lives in this process only,
    # so due_at is the sole record that survives a restart inside the window.
    due_at = None if wanted == "rejected" else time.time() + LEAD_TIME.total_seconds()
    if not transition(conn, post_id, "asked", wanted, due_at):
        await query.edit_message_text(
            f"{post_id} is no longer awaiting an answer — ignored. It was already answered, "
            f"or the 24h window passed and it went back in the queue."
        )
        return

    if verdict == "no":
        await query.edit_message_text(f"{post_id} rejected — slot skipped, next one is same type.")
        return

    await query.edit_message_text(f"{post_id} approved — publishing in 24h.")
    for job in context.job_queue.get_jobs_by_name(post_id):
        job.schedule_removal()  # the expire job, which shares the post's bare id as its name
    context.job_queue.run_once(
        publish_job, due_at - time.time(), data=post_id, name=f"publish:{post_id}"
    )


async def expire(context: ContextTypes.DEFAULT_TYPE) -> None:
    """No response inside the window. Skip the slot but keep the item at the front."""
    post_id = context.job.data
    # Refused whenever an answer already came in — including the rejected case, whose
    # expire job is never cancelled and so always fires here. That is the normal path,
    # not an error, which is why nothing is reported when the move does not happen.
    if transition(db(), post_id, "asked", "pending"):
        await context.bot.send_message(CHAT_ID, f"No answer on {post_id} — skipped, will re-ask.")


async def publish_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Publish an approved post at its slot. Failure here is terminal, never a retry.

    `publishing` is claimed before a single call goes out, so a post in flight is
    distinguishable from one waiting and one that failed — and a process that dies mid-call
    leaves the post visibly stuck rather than looking approved and due.

    Every failure lands in `failed`, including ones that clearly published nothing. The
    reason is the last call, `media_publish`: it is not reversible, and a timeout on it far
    more likely means Meta published and the response was lost than that nothing happened.
    Automatic recovery cannot tell those apart, so it does not get to try.
    """
    post_id = context.job.data
    conn = db()
    if not transition(conn, post_id, "approved", "publishing"):
        await context.bot.send_message(
            CHAT_ID,
            f"{post_id} reached its slot but was not approved — nothing published. "
            f"Something moved it after approval; the slot is lost.",
        )
        return

    try:
        row = conn.execute("SELECT caption FROM posts WHERE id=?", (post_id,)).fetchone()
        # to_thread because pub.publish is blocking requests plus a fixed wait — seconds
        # during which the bot would otherwise answer no approvals at all.
        media_id = await asyncio.to_thread(
            pub.publish, post_id, row["caption"], IG_USER_ID, IG_TOKEN, BASE_URL
        )
    except Exception as exc:  # noqa: BLE001 — a post stuck mid-flight is worse than any crash
        log.exception("%s failed to publish", post_id)
        transition(conn, post_id, "publishing", "failed")
        await context.bot.send_message(
            CHAT_ID,
            f"{post_id} FAILED and will NOT be retried automatically.\n\n"
            f"{type(exc).__name__}: {exc}"[:1000] + "\n\n"
            f"Check the account before the next slot. Meta may have published it anyway — "
            f"if it is on the feed, record it as posted, or the checkerboard will count "
            f"this card type as unposted and repeat it.",
        )
        return

    if not transition(conn, post_id, "publishing", "posted"):
        # On the feed but the row disagrees, so posted_ord never advanced and parity is now
        # read from a stale last-posted. Needs a human.
        log.error("%s published as %s but was not in 'publishing'", post_id, media_id)
    await context.bot.send_message(CHAT_ID, f"{post_id} posted ({media_id}).")


async def rearm(app: Application) -> None:
    """Rebuild the publish jobs a restart threw away. Runs once, before polling starts.

    Approval schedules an in-memory job and nothing else, so before due_at a reboot in the
    24h window lost the post in silence: it sat approved for ever while everything of its
    card type queued up behind it.

    Overdue posts are re-asked rather than published — see `approved_slots`.
    """
    conn, now = db(), time.time()
    later, overdue = approved_slots(conn, now)
    for row in later:
        app.job_queue.run_once(
            publish_job, row["due_at"] - now, data=row["id"], name=f"publish:{row['id']}"
        )
    for row in overdue:
        if transition(conn, row["id"], "approved", "pending"):
            await app.bot.send_message(
                CHAT_ID, f"{row['id']} was approved but its slot passed while the bot was "
                         f"down — back in the queue, and it will be asked again."
            )
    # A post left in 'publishing' belonged to a process that no longer exists, so nothing
    # will ever finish it. Say so rather than let it sit in a state nobody is watching.
    for row in conn.execute("SELECT id FROM posts WHERE status='publishing'").fetchall():
        if transition(conn, row["id"], "publishing", "failed"):
            await app.bot.send_message(
                CHAT_ID,
                f"{row['id']} was mid-publish when the bot stopped, so it may or may not "
                f"have gone out. Marked failed — check the account and record it as posted "
                f"if it is there.",
            )

    if later or overdue:
        log.info("re-armed %d approved post(s), re-queued %d overdue", len(later), len(overdue))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send every unhandled exception to Telegram. Nothing here is watched otherwise.

    The poster runs headless on a VM with no dashboard and no alerting, so an error that
    only reaches the log is an error nobody sees until a slot has quietly passed empty.
    Telegram is already the operator's channel; this makes it the error channel too.
    """
    log.error("unhandled exception", exc_info=context.error)
    # Telegram rejects a message over 4096 chars, and a rejection inside the error
    # handler loses the very alert this exists to deliver. Truncate rather than risk it.
    await context.bot.send_message(CHAT_ID, f"Bot error: {context.error}"[:3500])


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

    # Never against a fresh queue.db unless asked: see postqueue.require_db.
    if "--init" not in sys.argv:
        require_db()

    app = Application.builder().token(env("TELEGRAM_BOT_TOKEN")).post_init(rearm).build()
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_error_handler(on_error)
    app.job_queue.run_repeating(ask, POST_EVERY.total_seconds(), first=10)
    log.info("still waters poster up — asking every %s", POST_EVERY)
    app.run_polling()
