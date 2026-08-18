"""The post queue. Kept free of any Telegram import so the parity rule stays testable.

Two logical queues (text / landscape) live in one table. The scheduler alternates
between them, so the checkerboard grid cannot drift out of parity — not even when a
post is rejected mid-quarter.
"""
from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import licence  # noqa: E402  — same rules the studio renders under
DB = ROOT / "queue.db"
TYPES = ("text", "landscape")


def db(path: Path | str = DB) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS posts ("
        "  id TEXT PRIMARY KEY, card_type TEXT, caption TEXT,"
        # status moves pending -> asked -> approved -> publishing -> posted, and leaves
        # that line for rejected (skipped by the operator) or failed (the publish broke
        # and will not be retried). Only 'pending' is ever offered again.
        "  status TEXT DEFAULT 'pending', seq INTEGER,"
        # posted_ord, not seq, decides what posted last: rejections make posts run out
        # of content order, and parity has to follow the feed, not the file.
        "  posted_ord INTEGER,"
        # When an approved post is due to publish, as a unix timestamp. Held on disk
        # because the job that publishes it lives only in memory: without this a restart
        # inside the 24h window loses the post silently.
        "  due_at REAL)"
    )
    try:
        conn.execute("ALTER TABLE posts ADD COLUMN due_at REAL")
    except sqlite3.OperationalError as exc:
        # Already there — the normal case for every database except one written before
        # due_at existed. Anything else is a real problem and must not be swallowed.
        if "duplicate column" not in str(exc):
            raise
    conn.row_factory = sqlite3.Row
    return conn


def require_db(path: Path = DB) -> None:
    """Refuse to run against a database that does not exist yet.

    `queue.db` is server-side state and is deliberately never committed, so a rebuilt or
    restored VM starts with nothing. Left alone the bot would recreate the table, register
    the whole quarter from content/*.yaml as pending, and republish posts that already went
    out — the one class of failure this design calls unacceptable. Requiring an explicit
    gesture turns "the whole quarter reposts" into a slipped slot and a loud error.

    Empty counts as missing: a stray `sqlite3.connect` leaves a 0-byte file behind, which
    would otherwise sail through an existence check into exactly the same republish.
    """
    if path.exists() and path.stat().st_size:
        return
    raise SystemExit(
        f"{path} is missing or empty. Starting now would re-register every post in "
        f"content/*.yaml and republish ones already on the feed.\n"
        f"Restore the backup — or, if this genuinely is the first run, start once with --init."
    )


def sync_content(conn: sqlite3.Connection, root: Path = ROOT, pull: bool = True) -> None:
    """Register any new posts from the repo. Content only ever flows one way: laptop -> here."""
    if pull:
        subprocess.run(["git", "pull", "--ff-only"], cwd=root, check=False, capture_output=True)
    for path in sorted((root / "content").glob("*.yaml")):
        for i, entry in enumerate(yaml.safe_load(path.read_text()) or []):
            # The studio skips posts it could not render, but leaves them in the YAML.
            # Without this gate one of those enters the queue with no slides, its
            # send fails forever, and its whole card type is blocked behind it.
            if not (root / "out" / f"{entry['id']}-5.png").exists():
                continue
            # Captions are read straight from YAML here, so a caption edited after
            # rendering would otherwise ship without its required copyright notice.
            try:
                licence.check(entry)
            except licence.LicenceError as exc:
                print(f"REFUSING to queue {exc}", file=sys.stderr)
                continue
            conn.execute(
                "INSERT OR IGNORE INTO posts (id, card_type, caption, seq) VALUES (?,?,?,?)",
                (entry["id"], entry["card_type"], entry["caption"], i),
            )
    conn.commit()


def approved_slots(
    conn: sqlite3.Connection, now: float
) -> tuple[list[sqlite3.Row], list[sqlite3.Row]]:
    """Split the approved posts into (still to come, already overdue) as of `now`.

    Read on startup to rebuild the publish jobs a restart threw away. The two halves get
    opposite treatment: a slot still in the future is re-armed and publishes on time, while
    an overdue one is handed back to the queue to be asked again rather than published.
    Publishing something approved at an unknown point in the past is the unreviewed-content
    case this design refuses outright, and a skipped slot is a non-event beside it.

    A post approved before this column existed has no due_at and counts as overdue — with
    no slot on record there is no way to tell whether its moment has already passed.
    """
    later, overdue = [], []
    for row in conn.execute("SELECT id, due_at FROM posts WHERE status='approved'").fetchall():
        (later if row["due_at"] and row["due_at"] > now else overdue).append(row)
    return later, overdue


def next_post(conn: sqlite3.Connection) -> sqlite3.Row | None:
    """Never return the same card_type twice running.

    Parity is structural rather than a rule someone has to remember. Break the
    checkerboard once and the grid looks random from then on — so a rejection pulls
    the next item of the SAME type, never the next item overall.
    """
    asked = conn.execute("SELECT * FROM posts WHERE status='asked' ORDER BY seq LIMIT 1").fetchone()
    if asked:
        return asked  # bot restarted mid-window; re-ask rather than lose the item

    last = conn.execute(
        "SELECT card_type FROM posts WHERE status='posted' ORDER BY posted_ord DESC LIMIT 1"
    ).fetchone()
    wanted = "landscape" if last and last["card_type"] == "text" else "text"
    return conn.execute(
        "SELECT * FROM posts WHERE status='pending' AND card_type=? ORDER BY seq LIMIT 1", (wanted,)
    ).fetchone()


def transition(
    conn: sqlite3.Connection, post_id: str, frm: str, to: str, due_at: float | None = None
) -> bool:
    """Move a post between statuses, refusing unless it is in the status the caller expects.

    Every status write goes through here; there is no unguarded one left. The expected
    status rides in the UPDATE's own WHERE clause, so the check and the write are a single
    atomic statement — a read-then-write would leave a window for the row to change
    underneath the caller, which is precisely the bug being closed.

    Two failures this shuts, both of which corrupt the feed rather than merely erroring:

    - A second tap on Approve publishing the same carousel twice. The first tap leaves the
      post 'approved', so the second finds nothing in 'asked' and schedules no second job.
    - An approval arriving after the window expired and re-queued the post, moving it out
      of turn. Parity follows Post order rather than Content order, so one such move breaks
      the Checkerboard for good — it cannot be repaired by any later post.

    Returns whether the move happened. Callers decide how loud to be: a refusal is an
    operator error worth reporting in `on_button`, and routine in `expire`, which fires on
    every rejected post long after the answer came in.
    """
    cur = conn.execute(
        # COALESCE so a caller with no slot to record leaves any existing one alone.
        # Approval writes the status and the slot in one statement: recording the slot
        # separately would let a crash land between them, leaving a post approved with
        # nothing to re-arm it from.
        "UPDATE posts SET status=?, due_at=COALESCE(?, due_at) WHERE id=? AND status=?",
        (to, due_at, post_id, frm),
    )
    if not cur.rowcount:
        conn.rollback()
        return False
    if to == "posted":
        conn.execute(
            "UPDATE posts SET posted_ord = (SELECT COALESCE(MAX(posted_ord), 0) + 1 FROM posts)"
            " WHERE id=?",
            (post_id,),
        )
    conn.commit()
    return True
