"""Module-local SQLite store for DSDS play sessions.

The platform has its own store (``platform_app.store``) owned by another
agent; DSDS keeps its persistence here so it stays independently runnable
(e.g. its own Dockerfile / Render deploy). One table, parameterised SQL,
a lock around writes. Override the DB location with ``DSDS_DB_PATH``.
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

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    case_id    TEXT PRIMARY KEY,
    payload    TEXT NOT NULL,
    updated_at REAL NOT NULL
)
"""


def db_path() -> Path:
    """Resolve the SQLite file at call time so tests can point it at a tmp dir."""
    return Path(os.environ.get("DSDS_DB_PATH") or DEFAULT_DB)


def _connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute(_SCHEMA)
    return conn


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
