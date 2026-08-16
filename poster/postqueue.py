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
        "  status TEXT DEFAULT 'pending', seq INTEGER,"
        # posted_ord, not seq, decides what posted last: rejections make posts run out
        # of content order, and parity has to follow the feed, not the file.
        "  posted_ord INTEGER)"
    )
    conn.row_factory = sqlite3.Row
    return conn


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


def set_status(conn: sqlite3.Connection, post_id: str, status: str) -> None:
    conn.execute("UPDATE posts SET status=? WHERE id=?", (status, post_id))
    if status == "posted":
        conn.execute(
            "UPDATE posts SET posted_ord = (SELECT COALESCE(MAX(posted_ord), 0) + 1 FROM posts)"
            " WHERE id=?",
            (post_id,),
        )
    conn.commit()
