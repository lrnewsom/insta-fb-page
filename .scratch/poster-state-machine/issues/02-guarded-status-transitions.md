# 02 — Guarded status transitions

**What to build:** Every status change states the status it expects to move *from*, and
fails when the post is not in it. Today `set_status` writes unconditionally, so two
plausible sequences corrupt the feed:

- Approve tapped twice — or an old message's Approve tapped after the fact — publishes
  the same carousel to Instagram more than once.
- An approval arriving after the window already expired and re-asked the post moves it
  out of turn, and Parity follows Post order, so the Checkerboard is broken permanently.

Route every caller through the guarded form. There is no legitimate unguarded status
write left after this.

**Blocked by:** None — can start immediately.

**Status:** done

- [x] A transition whose expected from-status does not match is refused, and the refusal is visible
- [x] Tapping Approve twice on the same post publishes it once
- [x] An approval arriving after the post was re-asked does not publish it out of turn
- [x] Every status write in the poster routes through the guarded form
- [x] The existing parity tests still pass

## Comments

`set_status` is gone, replaced by `transition(conn, id, frm, to)` in `poster/postqueue.py`.
The expected status rides in the UPDATE's own WHERE clause, so the check and the write are
one atomic statement rather than a read followed by a write with a window between them.
All six call sites in `bot.py` and all of the tests route through it; no unguarded status
write remains.

Two call sites needed thought rather than a mechanical swap:

- `ask` expects `post["status"]`, not `"pending"` — `next_post` deliberately hands back a
  post already in `asked` when the bot restarted mid-window, and a hardcoded `pending`
  would have refused every re-ask.
- `expire` reports nothing when the move is refused. Its job is never cancelled on
  rejection, so it fires 24h later for every rejected post and is refused as a matter of
  course. That is the normal path, not an error worth a message.

Three new tests in `poster/test_postqueue.py` cover the guard: a second Approve, a late
Approve after expiry re-queued the post, and that a refused transition leaves `posted_ord`
alone — parity is read from that column, so a half-applied refusal would break the
checkerboard as surely as the bug did.

All 8 queue tests pass. Not runtime-verified against Telegram: `python-telegram-bot` is
not installed on this laptop, so the `bot.py` edits are syntax-checked only.
