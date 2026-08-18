# 05 — Refuse to start on an empty database

**What to build:** Starting the bot against a `queue.db` that does not exist yet exits
loudly unless explicitly initialised. `queue.db` is server-side state and is deliberately
never committed, so a rebuilt or restored VM starts with nothing — and the bot cheerfully
recreates the table, re-registers the entire quarter from the YAML, and republishes Posts
that already went out.

Requiring an explicit gesture turns "the whole quarter reposts to the feed" into a
slipped Slot and an obvious error.

**Blocked by:** None — can start immediately.

**Status:** done

- [x] Starting with no queue.db present exits with an error explaining what to do
- [x] The explicit initialisation path creates the database and starts normally
- [x] An existing queue.db starts normally with no extra flag
- [x] The tests, which build throwaway databases, are unaffected

## Comments

Implemented as `require_db` in `poster/postqueue.py`, called from the entrypoint unless
`--init` is passed. Empty counts as missing as well as absent: a stray `sqlite3.connect`
leaves a 0-byte file that would otherwise pass an existence check straight into the
republish it exists to prevent.

Verified against a missing file, a 0-byte file and a real database — the first two refuse,
the third starts. Both test suites still pass; they build throwaway databases through
`db()`, which is untouched.

First run on the VM is `python3 poster/bot.py --init`; the systemd unit takes no flag.
