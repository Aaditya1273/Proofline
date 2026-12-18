"""SQLite persistence (stdlib). Versioned migrations run on connect."""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

MIGRATIONS: list[str] = [
    # v1
    """
    CREATE TABLE users (
        telegram_id     INTEGER PRIMARY KEY,
        language        TEXT NOT NULL DEFAULT 'en',
        startup_name    TEXT NOT NULL DEFAULT '',
        hypothesis      TEXT NOT NULL DEFAULT '',
        target_customer TEXT NOT NULL DEFAULT '',
        created_at      TEXT NOT NULL
    );
    CREATE TABLE evidence (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id             INTEGER NOT NULL REFERENCES users(telegram_id) ON DELETE CASCADE,
        source_key          TEXT UNIQUE,
        created_at          TEXT NOT NULL,
        language            TEXT NOT NULL DEFAULT 'en',
        transcript_redacted TEXT NOT NULL,
        customer_label      TEXT NOT NULL,
        customer_role       TEXT NOT NULL DEFAULT '',
        problem             TEXT NOT NULL DEFAULT '',
        current_workaround  TEXT NOT NULL DEFAULT '',
        signals             TEXT NOT NULL DEFAULT '[]',
        summary             TEXT NOT NULL DEFAULT '[]',
        first_pass_grade    INTEGER NOT NULL,
        ai_grade            INTEGER NOT NULL,
        founder_grade       INTEGER,
        status              TEXT NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending','accepted','overridden','discarded')),
        override_reason     TEXT,
        biases              TEXT NOT NULL DEFAULT '[]',
        reasons             TEXT NOT NULL DEFAULT '[]',
        next_question       TEXT NOT NULL DEFAULT '',
        hypothesis_relation TEXT NOT NULL DEFAULT 'neutral',
        critic_changes      TEXT NOT NULL DEFAULT '',
        unverified_quotes   INTEGER NOT NULL DEFAULT 0,
        prompt_version      TEXT NOT NULL,
        model_id            TEXT NOT NULL,
        llm_calls           INTEGER NOT NULL DEFAULT 0,
        tokens_used         INTEGER NOT NULL DEFAULT 0,
        latency_ms          INTEGER NOT NULL DEFAULT 0,
        decided_at          TEXT
    );
    CREATE INDEX evidence_user ON evidence(user_id, created_at);
    """,
]

JSON_COLS = ("signals", "summary", "biases", "reasons")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Repo:
    def __init__(self, path: str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA journal_mode = WAL")
        self._migrate()

    def _migrate(self) -> None:
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        for i, sql in enumerate(MIGRATIONS[version:], start=version + 1):
            self.db.executescript(f"BEGIN; {sql}; PRAGMA user_version = {i}; COMMIT;")

    # users
    def get_user(self, uid: int) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM users WHERE telegram_id = ?", (uid,)).fetchone()
        return dict(row) if row else None

    def upsert_user(self, uid: int, **fields: str) -> None:
        self.db.execute(
            "INSERT INTO users (telegram_id, created_at) VALUES (?, ?) ON CONFLICT DO NOTHING",
            (uid, now()),
        )
        for k, v in fields.items():
            if k not in {"language", "startup_name", "hypothesis", "target_customer"}:
                raise ValueError(k)
            self.db.execute(f"UPDATE users SET {k} = ? WHERE telegram_id = ?", (v, uid))

    def delete_user(self, uid: int) -> int:
        n = self.db.execute("DELETE FROM evidence WHERE user_id = ?", (uid,)).rowcount
        self.db.execute("DELETE FROM users WHERE telegram_id = ?", (uid,))
        return int(n)

    # evidence
    def insert_evidence(self, row: dict[str, Any]) -> int:
        row = {
            k: json.dumps(v, ensure_ascii=False) if k in JSON_COLS else v for k, v in row.items()
        }
        row.setdefault("created_at", now())
        cols = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        cur = self.db.execute(
            f"INSERT INTO evidence ({cols}) VALUES ({marks})", tuple(row.values())
        )
        return int(cur.lastrowid or 0)

    def evidence_by_source(self, source_key: str) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT * FROM evidence WHERE source_key = ?", (source_key,)
        ).fetchone()
        return _decode(row) if row else None

    def get_evidence(self, eid: int) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM evidence WHERE id = ?", (eid,)).fetchone()
        return _decode(row) if row else None

    def update_evidence(self, eid: int, **fields: Any) -> None:
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE evidence SET {sets} WHERE id = ?", (*fields.values(), eid))

    def list_evidence(
        self,
        uid: int,
        limit: int = 10,
        offset: int = 0,
        status: tuple[str, ...] | None = None,
        since: str | None = None,
    ) -> list[dict[str, Any]]:
        q = "SELECT * FROM evidence WHERE user_id = ?"
        args: list[Any] = [uid]
        if status:
            q += f" AND status IN ({', '.join('?' for _ in status)})"
            args += list(status)
        if since:
            q += " AND created_at >= ?"
            args.append(since)
        q += " ORDER BY id DESC LIMIT ? OFFSET ?"
        return [_decode(r) for r in self.db.execute(q, (*args, limit, offset)).fetchall()]

    def count_evidence(self, uid: int) -> int:
        return int(
            self.db.execute("SELECT COUNT(*) FROM evidence WHERE user_id = ?", (uid,)).fetchone()[0]
        )

    def count_recent(self, uid: int, within: timedelta) -> int:
        since = (datetime.now(UTC) - within).isoformat(timespec="seconds")
        q = "SELECT COUNT(*) FROM evidence WHERE user_id = ? AND created_at >= ?"
        return int(self.db.execute(q, (uid, since)).fetchone()[0])

    def usage_stats(self) -> dict[str, float]:
        row = self.db.execute(
            "SELECT COUNT(*), AVG(llm_calls), AVG(tokens_used), AVG(latency_ms), MAX(tokens_used) "
            "FROM evidence"
        ).fetchone()
        keys = ("items", "avg_calls", "avg_tokens", "avg_latency_ms", "max_tokens")
        return {k: float(v or 0) for k, v in zip(keys, row, strict=True)}


def _decode(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    for k in JSON_COLS:
        d[k] = json.loads(d[k])
    return d
