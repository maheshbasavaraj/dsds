"""Module-local SQLite store for DSDS play sessions and the review queue.

The platform has its own store (``platform_app.store``) owned by another
agent; DSDS keeps its persistence here so it stays independently runnable
(e.g. its own Dockerfile / Render deploy). Parameterised SQL, a lock around
writes. Override the DB location with ``DSDS_DB_PATH``.

Two tables live in the same file:

``sessions``
    One graded, resumable play session per ``case_id``.
``review_items``
    Spaced-review queue: one row per (client, case, decision) that the client
    missed or skipped. A *client* is an opaque string the frontend generates
    and keeps in ``localStorage``; it is the only identity this module knows.

Review scheduling (SM-2-lite)
------------------------------
* A failed grade (score < 3) walks a fixed ladder of 1 → 3 → 7 → 16 days.
  The first miss of an item lands on the 1-day rung; each consecutive miss
  advances one rung and the ladder caps at 16 days. A miss after a correct
  answer restarts the ladder at 1 day.
* A correct grade (score >= 3) eases the item out to 16 days in one step.
* ``ease`` is carried like SM-2's easiness factor (2.5 start, ±0.1/0.08
  steps, clamped to 1.3–2.6) for later tuning; the interval itself comes from
  the ladder above so the schedule stays predictable.
* ``due_at`` is epoch seconds (same clock as ``saved_at``), so a client turns
  it into a Date with ``new Date(due_at * 1000)``.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "dsds_sessions.sqlite3"

DAY_SECONDS = 86400.0
#: Fixed rungs for missed decisions: 1 day → 3 days → 7 days → 16 days.
REVIEW_LADDER_DAYS: tuple[int, ...] = (1, 3, 7, 16)
#: A correct re-answer eases the item out to this many days.
REVIEW_EASE_OUT_DAYS = 16
REVIEW_DEFAULT_EASE = 2.5
REVIEW_MIN_EASE = 1.3
REVIEW_MAX_EASE = 2.6
FAIL_SCORE = 3  # score < 3 is a miss

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    case_id    TEXT PRIMARY KEY,
    payload    TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS review_items (
    client_id     TEXT NOT NULL,
    case_id       TEXT NOT NULL,
    decision_id   TEXT NOT NULL,
    ease          REAL NOT NULL,
    interval_days INTEGER NOT NULL,
    due_at        REAL NOT NULL,
    last_grade    INTEGER NOT NULL,
    ladder_step   INTEGER NOT NULL DEFAULT 0,
    created_at    REAL NOT NULL,
    updated_at    REAL NOT NULL,
    PRIMARY KEY (client_id, case_id, decision_id)
);

CREATE INDEX IF NOT EXISTS idx_review_items_due
    ON review_items (client_id, due_at);
"""


def db_path() -> Path:
    """Resolve the SQLite file at call time so tests can point it at a tmp dir."""
    return Path(os.environ.get("DSDS_DB_PATH") or DEFAULT_DB)


def _connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    return conn


# ---------------------------------------------------------------- sessions
def save_session(case_id: str, payload: dict[str, Any]) -> float:
    """Insert or replace the saved session for a case; returns saved_at."""
    saved_at = time.time()
    stored = {**payload, "saved_at": saved_at}
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO sessions (case_id, payload, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(case_id) DO UPDATE SET payload = excluded.payload, "
                "updated_at = excluded.updated_at",
                (case_id, json.dumps(stored), saved_at),
            )
            conn.commit()
        finally:
            conn.close()
    return saved_at


def load_session(case_id: str) -> dict[str, Any] | None:
    """Return the saved payload for a case, or None."""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT payload FROM sessions WHERE case_id = ?", (case_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    try:
        return json.loads(row["payload"])
    except (TypeError, ValueError):
        return None


def delete_session(case_id: str) -> bool:
    """Delete a saved session; True if a row existed."""
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM sessions WHERE case_id = ?", (case_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


# ---------------------------------------------------------------- review queue
def _item_public(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "client": row["client_id"],
        "case_id": row["case_id"],
        "decision_id": row["decision_id"],
        "ease": round(float(row["ease"]), 3),
        "interval_days": int(row["interval_days"]),
        "due_at": float(row["due_at"]),
        "last_grade": int(row["last_grade"]),
    }


def _due_public(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "case_id": row["case_id"],
        "decision_id": row["decision_id"],
        "due_at": float(row["due_at"]),
        "interval_days": int(row["interval_days"]),
    }


def _next_ease(prev_ease: float, score: int) -> float:
    """SM-2 easiness update, clamped; stored for tuning, not used for intervals."""
    delta = 0.1 - (5 - score) * (0.08 + (5 - score) * 0.02)
    return round(min(REVIEW_MAX_EASE, max(REVIEW_MIN_EASE, prev_ease + delta)), 3)


def get_review_item(
    client_id: str, case_id: str, decision_id: str
) -> dict[str, Any] | None:
    """Return one tracked review item for a client, or None."""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT * FROM review_items WHERE client_id = ? AND case_id = ? "
            "AND decision_id = ?",
            (client_id, case_id, decision_id),
        ).fetchone()
    finally:
        conn.close()
    return _item_public(row) if row is not None else None


def record_review(
    client_id: str,
    case_id: str,
    decision_id: str,
    score: int,
    *,
    now: float | None = None,
) -> dict[str, Any]:
    """Record/reschedule one review grade and return the stored item.

    Missing the item (score < 3) advances the 1 → 3 → 7 → 16 day ladder; a
    correct answer (score >= 3) eases it out to 16 days and resets the ladder.
    ``now`` is injectable for tests; it defaults to the wall clock.
    """
    if isinstance(score, bool) or not isinstance(score, int) or not 1 <= score <= 5:
        raise ValueError("score must be an integer between 1 and 5")
    stamp = time.time() if now is None else float(now)
    with _LOCK:
        conn = _connect()
        try:
            prev = conn.execute(
                "SELECT * FROM review_items WHERE client_id = ? AND case_id = ? "
                "AND decision_id = ?",
                (client_id, case_id, decision_id),
            ).fetchone()
            prev_ease = float(prev["ease"]) if prev is not None else REVIEW_DEFAULT_EASE
            if score < FAIL_SCORE:
                last = len(REVIEW_LADDER_DAYS) - 1
                if prev is not None and int(prev["last_grade"]) < FAIL_SCORE:
                    step = min(int(prev["ladder_step"]) + 1, last)
                else:
                    step = 0
                interval_days = REVIEW_LADDER_DAYS[step]
            else:
                step = 0
                interval_days = REVIEW_EASE_OUT_DAYS
            ease = _next_ease(prev_ease, score)
            due_at = stamp + interval_days * DAY_SECONDS
            conn.execute(
                "INSERT INTO review_items (client_id, case_id, decision_id, ease, "
                "interval_days, due_at, last_grade, ladder_step, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(client_id, case_id, decision_id) DO UPDATE SET "
                "ease = excluded.ease, interval_days = excluded.interval_days, "
                "due_at = excluded.due_at, last_grade = excluded.last_grade, "
                "ladder_step = excluded.ladder_step, updated_at = excluded.updated_at",
                (
                    client_id,
                    case_id,
                    decision_id,
                    ease,
                    interval_days,
                    due_at,
                    score,
                    step,
                    stamp,
                    stamp,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM review_items WHERE client_id = ? AND case_id = ? "
                "AND decision_id = ?",
                (client_id, case_id, decision_id),
            ).fetchone()
        finally:
            conn.close()
    return _item_public(row)


def note_answer(
    client_id: str, case_id: str, decision_id: str, score: int
) -> dict[str, Any] | None:
    """Bookkeeping for the ordinary play routes (answer / session save).

    Auto-tracking only *creates* a row for a fresh miss and *eases out* an
    already-tracked row on a correct answer. It never advances a failing
    ladder: replaying a miss must go through :func:`record_review` (the
    ``/api/review/grade`` route) so re-saving a session cannot inflate the
    interval. Returns the stored item, or None when nothing was written.
    """
    existing = get_review_item(client_id, case_id, decision_id)
    if score < FAIL_SCORE:
        if existing is not None:
            return None
        return record_review(client_id, case_id, decision_id, score)
    if existing is None:
        return None
    if int(existing["last_grade"]) >= FAIL_SCORE and int(existing["interval_days"]) == REVIEW_EASE_OUT_DAYS:
        return None
    return record_review(client_id, case_id, decision_id, score)


def due_reviews(client_id: str, *, now: float | None = None) -> list[dict[str, Any]]:
    """Items for this client whose ``due_at`` has passed, earliest first."""
    stamp = time.time() if now is None else float(now)
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT case_id, decision_id, due_at, interval_days FROM review_items "
            "WHERE client_id = ? AND due_at <= ? "
            "ORDER BY due_at ASC, case_id ASC, decision_id ASC",
            (client_id, stamp),
        ).fetchall()
    finally:
        conn.close()
    return [_due_public(r) for r in rows]


def review_queue(client_id: str, *, now: float | None = None) -> dict[str, Any]:
    """The ``/api/review`` payload: due items, their count, and the next due time.

    ``next_due_at`` is the earliest ``due_at`` still in the future, or None
    when nothing else is scheduled. Unknown clients get an empty queue.
    """
    stamp = time.time() if now is None else float(now)
    due = due_reviews(client_id, now=stamp)
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT MIN(due_at) AS nxt FROM review_items "
            "WHERE client_id = ? AND due_at > ?",
            (client_id, stamp),
        ).fetchone()
    finally:
        conn.close()
    next_due = row["nxt"] if row is not None else None
    return {
        "due": due,
        "due_count": len(due),
        "next_due_at": float(next_due) if next_due is not None else None,
    }


def delete_review_item(client_id: str, case_id: str, decision_id: str) -> bool:
    """Drop one tracked item (e.g. after a clean replay); True if a row existed."""
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                "DELETE FROM review_items WHERE client_id = ? AND case_id = ? "
                "AND decision_id = ?",
                (client_id, case_id, decision_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
