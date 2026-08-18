# 03 — Slots survive a restart

**What to build:** An approved Post still publishes at its Slot after the bot restarts.
Today approval schedules an in-memory job and nothing else; a reboot in the 24h window
between Approval and the Slot loses the Post silently — it sits approved forever while
its whole Card type queues up behind it.

Record when each approved Post is due, and re-arm those jobs on startup.

A Post already overdue at boot is **re-asked, not auto-published**. Publishing something
approved at an unknown time in the past is exactly the unreviewed-content case this
design refuses; a Skip is a non-event by comparison.

**Blocked by:** 02 — the re-arm and the overdue path both change status, and must do so
through the guarded transition.

**Status:** done

- [x] An approved Post whose Slot is still in the future publishes at that Slot after a restart
- [x] An approved Post already overdue at boot is re-asked rather than published
- [x] Restarting twice inside one window does not schedule the same Post twice
- [x] An existing queue.db from before this change still opens

## Comments

`due_at REAL` on the posts table, written by the same UPDATE that records the approval —
`transition` gained an optional `due_at`, applied with COALESCE so every other caller leaves
any recorded slot alone. Writing the two separately would let a crash land between them and
leave a post approved with nothing to re-arm it from.

`rearm` runs as the Application's `post_init`, once, before polling starts. It reads
`approved_slots(conn, now)`, which splits approved posts into still-to-come and overdue:
the first half get their publish jobs rebuilt, the second half go back to pending and you
get told. A post approved before the column existed has no slot on record, so it counts as
overdue — there is no way to know whether its moment has passed, and re-asking is the safe
direction.

The publish job is now named `publish:<id>` rather than sharing the post's bare id with the
expire job. Nothing depended on the collision, but `get_jobs_by_name` in the approve path
was one refactor away from cancelling the wrong one.

No explicit double-schedule guard: `rearm` runs once per process, before any button can be
pressed, and each restart begins with an empty job queue. A guard against a collision that
cannot occur would be dead code.

Six new tests, 13 passing in the queue suite. The migration test builds a real pre-`due_at`
database, opens it through `db()`, and checks the existing row survives and still comes back
from `next_post`.

Not runtime-verified: `python-telegram-bot` is not installed on this laptop, so `rearm`'s
wiring — `post_init`, `job_queue.run_once`, `app.bot.send_message` — is syntax-checked only.
This is the ticket where that gap matters most; exercise it on the VM by approving a post,
restarting inside the window, and confirming it still publishes on time.
