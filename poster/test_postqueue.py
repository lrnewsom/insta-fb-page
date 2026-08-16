"""The check on queue parity — the one rule that silently ruins the grid if it breaks.

Run with `pytest poster/test_postqueue.py`, or `python3 poster/test_postqueue.py`.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from postqueue import db, next_post, set_status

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
        set_status(conn, post["id"], "posted")
    assert seen == ["text", "landscape", "text", "landscape", "text"], seen


def test_rejection_keeps_parity():
    """The whole reason for two queues: a reject must NOT hand the slot to the other type."""
    conn = fresh()
    first = next_post(conn)
    assert first["id"] == "t1"
    set_status(conn, first["id"], "rejected")

    after = next_post(conn)
    assert after["card_type"] == "text", "a rejected text post handed the slot to a landscape"
    assert after["id"] == "t2"


def test_no_response_re_asks_the_same_item():
    conn = fresh()
    post = next_post(conn)
    set_status(conn, post["id"], "asked")
    assert next_post(conn)["id"] == post["id"], "an unanswered post was dropped instead of re-asked"


def test_exhausted_type_returns_none_rather_than_breaking_parity():
    """Better to post nothing than to post two landscapes in a row."""
    conn = fresh()
    for pid in ("t1", "t2", "t3"):
        set_status(conn, pid, "posted")
    set_status(conn, "l1", "posted")  # last posted is landscape -> next must be text
    assert next_post(conn) is None


def test_empty_queue_is_none():
    conn = fresh()
    for pid, _ in PLAN:
        set_status(conn, pid, "posted")
    assert next_post(conn) is None


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all checks passed")
