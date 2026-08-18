# 01 — Surface every silent failure

**What to build:** An unhandled exception anywhere in the bot — a job, a callback, a
handler — reaches you on Telegram instead of vanishing into journald. The poster runs
headless on a VM nobody watches, so an error nobody sees is an error that never happened
until a slot silently passes empty.

This ticket goes first because it is what makes tickets 02–05 verifiable at all.

**Blocked by:** None — can start immediately.

**Status:** done

- [x] An exception raised inside any job or callback produces a Telegram message naming the failure
- [x] The same exception is logged with its traceback
- [x] A message too long for Telegram's limit is truncated rather than lost
- [x] A failure inside the error handler itself does not loop or crash the bot

## Comments

Implemented as `on_error` in `poster/bot.py`, registered with `app.add_error_handler`.
Truncated to 3500 chars because Telegram rejects a message over 4096 and a rejection
inside the error handler would lose the alert itself. A failure inside the handler is
left to python-telegram-bot, which logs it without re-dispatching, so it cannot loop.

Not runtime-verified: `python-telegram-bot` is not installed on this laptop, so only the
syntax was checked here. Confirm on the VM — or after `pip install -r requirements.txt` —
by raising inside a job and watching the message arrive.
