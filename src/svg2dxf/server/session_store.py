"""Thread-safe SQLite persistence for Assistant conversation history.

Stores saved chat sessions and their turns in a standalone SQLite database
(separate from the read-only data/tpdm.sqlite reference manual). Uses Python's
standard-library sqlite3 in WAL mode so it runs inside a read_only Docker
container with a single writable named volume and zero extra dependencies.
"""

import json
import sqlite3
import threading
import time
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'en',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    turn_count INTEGER NOT NULL DEFAULT 0,
    memory_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS turns (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    message TEXT NOT NULL,
    language TEXT NOT NULL,
    created_at REAL NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_turns_session_seq ON turns(session_id, seq);
CREATE INDEX IF NOT EXISTS idx_sessions_updated ON sessions(updated_at DESC);
"""


def new_memory():
    return {"places": {}, "evidence": {}, "current": None, "turns": []}


def auto_title(message, max_len=64):
    text = " ".join(str(message or "").split()).strip()
    if not text:
        return "Untitled conversation"
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1]
    if " " in cut and len(cut.rsplit(" ", 1)[0]) >= max_len // 2:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,.;:!?") + "…"


class SessionStore:
    """Persistent (file-backed) or ephemeral (:memory:) session history store."""

    def __init__(self, db_path=None):
        self._lock = threading.Lock()
        if db_path and str(db_path) != ":memory:":
            path = Path(db_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = str(path)
            self.persistent = True
        else:
            self.db_path = ":memory:"
            self.persistent = False
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._conn.execute("PRAGMA busy_timeout = 5000")
            if self.persistent:
                self._conn.execute("PRAGMA journal_mode = WAL")
                self._conn.execute("PRAGMA synchronous = NORMAL")
            self._conn.executescript(SCHEMA)
            self._conn.commit()
        if self.persistent:
            self.cleanup_orphaned_waiting()

    def close(self):
        with self._lock:
            self._conn.close()

    def cleanup_orphaned_waiting(self):
        """Convert interrupted 'waiting' turns from a prior process into cancelled.

        LangGraph interrupt checkpoints live in process RAM, so pending choices
        cannot be resumed after a backend restart. Converting them on startup
        keeps historical turns readable without dead selection buttons.
        """
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, language, payload_json FROM turns WHERE status = 'waiting'"
            ).fetchall()
            if not rows:
                return 0
            for row in rows:
                try:
                    payload = json.loads(row["payload_json"])
                except ValueError:
                    payload = {}
                zh = row["language"] == "zh-Hant"
                payload["status"] = "cancelled"
                payload["pending"] = None
                payload["answer"] = (
                    "後端重新啟動後待選項目已逾時，請重新提問。"
                    if zh
                    else "Pending selection expired after backend restart. Ask again to retry."
                )
                self._conn.execute(
                    "UPDATE turns SET status = 'cancelled', payload_json = ? WHERE id = ?",
                    (json.dumps(payload, ensure_ascii=False), row["id"]),
                )
            self._conn.commit()
            return len(rows)

    def exists(self, session_id):
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            return row is not None

    def count_all(self):
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM sessions").fetchone()
            return int(row["n"])

    def count_recent(self, since_ts):
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM sessions WHERE updated_at >= ?",
                (float(since_ts),),
            ).fetchone()
            return int(row["n"])

    def create_session(self, session_id, now=None, language="en", memory=None, title=""):
        ts = float(time.time() if now is None else now)
        mem = new_memory() if memory is None else memory
        with self._lock:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO sessions
                    (id, title, language, created_at, updated_at, turn_count, memory_json)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (session_id, title or "", language or "en", ts, ts, json.dumps(mem, ensure_ascii=False)),
            )
            self._conn.commit()

    def save_turn(self, session_id, turn, memory, now=None):
        ts = float(time.time() if now is None else now)
        clean_turn = {k: v for k, v in turn.items() if k != "thread_id"}
        turn_id = clean_turn["id"]
        message = str(clean_turn.get("message", ""))
        language = clean_turn.get("language") or "en"
        created_at = float(clean_turn.get("created_at") or ts)
        status = str(clean_turn.get("status") or "complete")
        payload_json = json.dumps(clean_turn, ensure_ascii=False)
        memory_json = json.dumps(memory or new_memory(), ensure_ascii=False)

        with self._lock:
            session_row = self._conn.execute(
                "SELECT title, created_at FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if session_row is None:
                title = auto_title(message)
                self._conn.execute(
                    """
                    INSERT INTO sessions
                        (id, title, language, created_at, updated_at, turn_count, memory_json)
                    VALUES (?, ?, ?, ?, ?, 0, ?)
                    """,
                    (session_id, title, language, created_at, ts, memory_json),
                )
            else:
                title = session_row["title"] or auto_title(message)

            existing = self._conn.execute(
                "SELECT seq FROM turns WHERE id = ? AND session_id = ?",
                (turn_id, session_id),
            ).fetchone()
            if existing is not None:
                seq = int(existing["seq"])
            else:
                max_row = self._conn.execute(
                    "SELECT COALESCE(MAX(seq), 0) AS m FROM turns WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                seq = int(max_row["m"]) + 1

            self._conn.execute(
                """
                INSERT OR REPLACE INTO turns
                    (id, session_id, seq, message, language, created_at, status, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (turn_id, session_id, seq, message, language, created_at, status, payload_json),
            )
            count_row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM turns WHERE session_id = ?", (session_id,)
            ).fetchone()
            turn_count = int(count_row["n"])
            self._conn.execute(
                """
                UPDATE sessions
                SET title = ?, language = ?, updated_at = ?, turn_count = ?, memory_json = ?
                WHERE id = ?
                """,
                (title, language, ts, turn_count, memory_json, session_id),
            )
            updated = self._conn.execute(
                "SELECT id, title, language, created_at, updated_at, turn_count FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            self._conn.commit()
            return dict(updated)

    def get_session(self, session_id, max_turns=20):
        with self._lock:
            row = self._conn.execute(
                """
                SELECT id, title, language, created_at, updated_at, turn_count, memory_json
                FROM sessions WHERE id = ?
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            turn_rows = self._conn.execute(
                """
                SELECT payload_json FROM (
                    SELECT seq, payload_json FROM turns
                    WHERE session_id = ?
                    ORDER BY seq DESC
                    LIMIT ?
                ) ORDER BY seq ASC
                """,
                (session_id, int(max_turns)),
            ).fetchall()
            turns = []
            for tr in turn_rows:
                try:
                    turns.append(json.loads(tr["payload_json"]))
                except ValueError:
                    continue
            try:
                memory = json.loads(row["memory_json"])
            except ValueError:
                memory = new_memory()
            return {
                "session": {
                    "id": row["id"],
                    "title": row["title"],
                    "language": row["language"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "turn_count": row["turn_count"],
                },
                "memory": memory,
                "turns": turns,
            }

    def list_sessions(self, query="", limit=100):
        q = (query or "").strip()
        with self._lock:
            if q:
                escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                like = f"%{escaped}%"
                rows = self._conn.execute(
                    """
                    SELECT DISTINCT s.id, s.title, s.language, s.created_at, s.updated_at, s.turn_count
                    FROM sessions s
                    LEFT JOIN turns t ON t.session_id = s.id
                    WHERE s.turn_count > 0
                      AND (
                        s.title LIKE ? ESCAPE '\\' COLLATE NOCASE
                        OR t.message LIKE ? ESCAPE '\\' COLLATE NOCASE
                      )
                    ORDER BY s.updated_at DESC
                    LIMIT ?
                    """,
                    (like, like, int(limit)),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    """
                    SELECT id, title, language, created_at, updated_at, turn_count
                    FROM sessions
                    WHERE turn_count > 0
                    ORDER BY updated_at DESC
                    LIMIT ?
                    """,
                    (int(limit),),
                ).fetchall()
            return [dict(r) for r in rows]

    def rename_session(self, session_id, title):
        clean = " ".join(str(title or "").split()).strip()
        with self._lock:
            cur = self._conn.execute(
                "UPDATE sessions SET title = ? WHERE id = ?",
                (clean, session_id),
            )
            if cur.rowcount == 0:
                return None
            row = self._conn.execute(
                "SELECT id, title, language, created_at, updated_at, turn_count FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            self._conn.commit()
            return dict(row)

    def delete_session(self, session_id):
        with self._lock:
            cur = self._conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def clear_all(self, exclude_ids=()):
        excluded = [sid for sid in exclude_ids if sid]
        with self._lock:
            if excluded:
                placeholders = ",".join("?" for _ in excluded)
                cur = self._conn.execute(
                    f"DELETE FROM sessions WHERE id NOT IN ({placeholders})",
                    excluded,
                )
            else:
                cur = self._conn.execute("DELETE FROM sessions")
            self._conn.commit()
            return cur.rowcount

    def prune_oldest(self, max_saved=200, min_age_seconds=3600, exclude_ids=()):
        """Remove oldest inactive sessions only when total saved exceeds max_saved."""
        cutoff = time.time() - float(min_age_seconds)
        excluded = set(exclude_ids or ())
        with self._lock:
            total = int(self._conn.execute("SELECT COUNT(*) AS n FROM sessions").fetchone()["n"])
            excess = total - int(max_saved)
            if excess <= 0:
                return 0
            candidates = self._conn.execute(
                "SELECT id FROM sessions WHERE updated_at < ? ORDER BY updated_at ASC",
                (cutoff,),
            ).fetchall()
            to_delete = [r["id"] for r in candidates if r["id"] not in excluded][:excess]
            if not to_delete:
                return 0
            placeholders = ",".join("?" for _ in to_delete)
            cur = self._conn.execute(
                f"DELETE FROM sessions WHERE id IN ({placeholders})",
                to_delete,
            )
            self._conn.commit()
            return cur.rowcount
