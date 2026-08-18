"""The check on queue parity — the one rule that silently ruins the grid if it breaks.

Run with `pytest poster/test_postqueue.py`, or `python3 poster/test_postqueue.py`.
"""
from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

from postqueue import approved_slots, db, next_post, transition

PLAN = [
    ("t1", "text"), ("l1", "landscape"),
    ("t2", "text"), ("l2", "landscape"),
    ("t3", "text"),
]


def fresh():
    tmp = Path(tempfile.mkdtemp()) / "q.db"
    conn = db(tmp)
    for seq, (pid, ctype) in enumerate(PLAN):
        conn.execute(
            "INSERT INTO posts (id, card_type, caption, seq) VALUES (?,?,?,?)", (pid, ctype, "c", seq)
        )
    conn.commit()
    return conn


def test_alternates_after_each_post():
    conn = fresh()
    seen = []
    for _ in range(5):
        post = next_post(conn)
        seen.append(post["card_type"])
        transition(conn, post["id"], "pending", "posted")
    assert seen == ["text", "landscape", "text", "landscape", "text"], seen


def test_rejection_keeps_parity():
    """The whole reason for two queues: a reject must NOT hand the slot to the other type."""
    conn = fresh()
    first = next_post(conn)
    assert first["id"] == "t1"
    transition(conn, first["id"], "pending", "rejected")

    after = next_post(conn)
    assert after["card_type"] == "text", "a rejected text post handed the slot to a landscape"
    assert after["id"] == "t2"


def test_no_response_re_asks_the_same_item():
    conn = fresh()
    post = next_post(conn)
    transition(conn, post["id"], "pending", "asked")
    assert next_post(conn)["id"] == post["id"], "an unanswered post was dropped instead of re-asked"


def test_exhausted_type_returns_none_rather_than_breaking_parity():
    """Better to post nothing than to post two landscapes in a row."""
    conn = fresh()
    for pid in ("t1", "t2", "t3"):
        transition(conn, pid, "pending", "posted")
    transition(conn, "l1", "pending", "posted")  # last posted is landscape -> next must be text
    assert next_post(conn) is None


def test_empty_queue_is_none():
    conn = fresh()
    for pid, _ in PLAN:
        transition(conn, pid, "pending", "posted")
    assert next_post(conn) is None


def test_a_stale_approve_cannot_publish_twice():
    """The double-publish guard. Tapping Approve twice must move the post exactly once."""
    conn = fresh()
    post = next_post(conn)
    assert transition(conn, post["id"], "pending", "asked")
    assert transition(conn, post["id"], "asked", "approved")
    assert not transition(conn, post["id"], "asked", "approved"), "a second Approve was accepted"


def test_a_refused_transition_changes_nothing():
    """A refusal must not half-apply — least of all posted_ord, which parity is read from."""
    conn = fresh()
    assert not transition(conn, "t1", "approved", "posted"), "moved a post that was pending"
    row = conn.execute("SELECT status, posted_ord FROM posts WHERE id='t1'").fetchone()
    assert row["status"] == "pending", row["status"]
    assert row["posted_ord"] is None, "a refused transition still advanced the post order"


def test_a_late_approval_cannot_jump_the_queue():
    """Expiry re-queues the post; an approval arriving afterwards must not resurrect it.

    Parity follows Post order, so publishing this one out of turn breaks the checkerboard
    permanently rather than merely posting late.
    """
    conn = fresh()
    post = next_post(conn)
    assert transition(conn, post["id"], "pending", "asked")
    assert transition(conn, post["id"], "asked", "pending"), "expiry failed to re-queue"
    assert not transition(conn, post["id"], "asked", "approved"), "a late Approve was accepted"


def test_approval_records_its_slot():
    conn = fresh()
    assert transition(conn, "t1", "pending", "asked")
    assert transition(conn, "t1", "asked", "approved", due_at=1000.0)
    assert conn.execute("SELECT due_at FROM posts WHERE id='t1'").fetchone()["due_at"] == 1000.0


def test_a_transition_without_a_slot_leaves_the_recorded_one_alone():
    """Every other transition passes no due_at, and must not wipe the slot as a side effect."""
    conn = fresh()
    transition(conn, "t1", "pending", "asked")
    transition(conn, "t1", "asked", "approved", due_at=1000.0)
    transition(conn, "t1", "approved", "posted")
    assert conn.execute("SELECT due_at FROM posts WHERE id='t1'").fetchone()["due_at"] == 1000.0


def test_slots_split_into_still_to_come_and_overdue():
    conn = fresh()
    for pid, due in (("t1", 500.0), ("l1", 1500.0), ("t2", None)):
        transition(conn, pid, "pending", "asked")
        transition(conn, pid, "asked", "approved", due_at=due)

    later, overdue = approved_slots(conn, now=1000.0)
    assert [r["id"] for r in later] == ["l1"], "a future slot was treated as overdue"
    # t2 was approved with no slot on record — unknowable, so it must not publish.
    assert sorted(r["id"] for r in overdue) == ["t1", "t2"], [r["id"] for r in overdue]


def test_only_approved_posts_are_re_armed():
    conn = fresh()
    transition(conn, "t1", "pending", "asked")
    assert approved_slots(conn, now=1000.0) == ([], [])


def test_a_database_written_before_due_at_still_opens():
    """The VM's queue.db predates the column, and must survive the upgrade with its rows."""
    path = Path(tempfile.mkdtemp()) / "old.db"
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE posts (id TEXT PRIMARY KEY, card_type TEXT, caption TEXT,"
        " status TEXT DEFAULT 'pending', seq INTEGER, posted_ord INTEGER)"
    )
    old.execute("INSERT INTO posts (id, card_type, caption, seq) VALUES ('t1','text','c',0)")
    old.commit()
    old.close()

    conn = db(path)
    assert conn.execute("SELECT due_at FROM posts WHERE id='t1'").fetchone()["due_at"] is None
    assert next_post(conn)["id"] == "t1", "the existing row did not survive the migration"
    assert db(path) is not None, "opening an already-migrated database failed"


def approve(conn, post_id, due_at=1000.0):
    """Walk a post to 'approved' the way the bot does, so tests start from a real state."""
    assert transition(conn, post_id, "pending", "asked")
    assert transition(conn, post_id, "asked", "approved", due_at=due_at)


def test_a_post_in_flight_is_never_re_armed():
    """'publishing' means a process that no longer exists had it. Never republish on a hunch."""
    conn = fresh()
    approve(conn, "t1")
    assert transition(conn, "t1", "approved", "publishing")
    assert approved_slots(conn, now=0.0) == ([], []), "an in-flight post was re-armed"


def test_a_failed_post_is_neither_re_armed_nor_re_offered():
    """A failed publish needs a human. It must not come back round on its own."""
    conn = fresh()
    approve(conn, "t1")
    transition(conn, "t1", "approved", "publishing")
    assert transition(conn, "t1", "publishing", "failed")

    assert approved_slots(conn, now=0.0) == ([], []), "a failed post was re-armed"
    assert next_post(conn)["id"] == "t2", "a failed post was offered for approval again"


def test_a_failed_post_does_not_advance_the_post_order():
    """Parity is read from posted_ord, so a failure must leave it exactly where it was."""
    conn = fresh()
    approve(conn, "t1")
    transition(conn, "t1", "approved", "publishing")
    transition(conn, "t1", "publishing", "failed")
    assert conn.execute("SELECT posted_ord FROM posts WHERE id='t1'").fetchone()["posted_ord"] is None
    assert next_post(conn)["card_type"] == "text", "a failed text post handed the slot to landscape"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all checks passed")
