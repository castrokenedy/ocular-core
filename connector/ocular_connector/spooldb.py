"""SQLite state of the durable spool (the only source of truth — memory never is).

Pragmas on every connection:
    journal_mode=WAL      readers never block the C-STORE writer
    synchronous=FULL      a COMMIT is on disk before it returns (power-loss safe
                          even in WAL mode; NORMAL could lose the last commits)
    busy_timeout=10000    concurrent associations wait instead of failing
    foreign_keys=ON       item_events → items

Item states:
    RECEIVING    intent recorded, bytes being written — never acknowledged
    STORED       durable file + row; queued for the first upload
    UPLOADING    an upload is in flight (back to STORED on restart)
    RETRY        last upload failed; waits for next_attempt_at (backoff)
    SYNCED       Gateway confirmed (stored or idempotent duplicate)
    QUARANTINED  kept for humans: invalid, conflicting or inconsistent (never auto-deleted)
    ABORTED      RECEIVING that never completed (no ACK was sent; sender retries)
    PURGED       SYNCED and removed from disk by the retention policy (row kept)

Only technical fields are stored: no patient name, id or birth date.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any


class State(StrEnum):
    RECEIVING = "RECEIVING"
    STORED = "STORED"
    UPLOADING = "UPLOADING"
    RETRY = "RETRY"
    SYNCED = "SYNCED"
    QUARANTINED = "QUARANTINED"
    ABORTED = "ABORTED"
    PURGED = "PURGED"


PENDING_SYNC = (State.STORED, State.RETRY, State.UPLOADING)
SCHEMA_VERSION = "1"

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
    id                   TEXT PRIMARY KEY,
    organization_id      TEXT,
    connector_id         TEXT,
    local_path           TEXT NOT NULL,
    sha256               TEXT,
    size_bytes           INTEGER,
    study_instance_uid   TEXT,
    series_instance_uid  TEXT,
    sop_instance_uid     TEXT,
    sop_class_uid        TEXT,
    transfer_syntax_uid  TEXT,
    calling_ae_title     TEXT,
    state                TEXT NOT NULL CHECK (state IN ({", ".join(f"'{s}'" for s in State)})),
    attempt_count        INTEGER NOT NULL DEFAULT 0,
    next_attempt_at      TEXT,
    last_error_code      TEXT,
    quarantine_reason    TEXT,
    remote_instance_id   TEXT,
    created_at           TEXT NOT NULL,
    stored_at            TEXT,
    synced_at            TEXT,
    updated_at           TEXT NOT NULL,
    purged_at            TEXT
);
-- Local idempotency: one live item per SOPInstanceUID. Quarantined/aborted rows
-- do not count, so a conflicting copy can be kept next to the first original.
CREATE UNIQUE INDEX IF NOT EXISTS ux_items_sop_live ON items (sop_instance_uid)
    WHERE state NOT IN ('QUARANTINED', 'ABORTED');
CREATE INDEX IF NOT EXISTS ix_items_due ON items (state, next_attempt_at);
CREATE INDEX IF NOT EXISTS ix_items_sha ON items (sha256);
CREATE TABLE IF NOT EXISTS item_events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id     TEXT NOT NULL REFERENCES items (id),
    at          TEXT NOT NULL,
    from_state  TEXT,
    to_state    TEXT NOT NULL,
    code        TEXT
);
CREATE INDEX IF NOT EXISTS ix_item_events_item ON item_events (item_id);
"""


def now_utc() -> datetime:
    return datetime.now(UTC)


def ts(value: datetime) -> str:
    """Fixed-width UTC timestamp: lexicographic order == chronological order."""
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_ts(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class Item:
    id: str
    organization_id: str | None
    connector_id: str | None
    local_path: str
    sha256: str | None
    size_bytes: int | None
    study_instance_uid: str | None
    series_instance_uid: str | None
    sop_instance_uid: str | None
    sop_class_uid: str | None
    transfer_syntax_uid: str | None
    calling_ae_title: str | None
    state: State
    attempt_count: int
    next_attempt_at: str | None
    last_error_code: str | None
    quarantine_reason: str | None
    remote_instance_id: str | None
    created_at: str
    stored_at: str | None
    synced_at: str | None
    updated_at: str
    purged_at: str | None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Item:
        values = dict(row)
        values["state"] = State(values["state"])
        return cls(**values)


class SpoolDatabase:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._init_lock = threading.Lock()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 10000")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA synchronous = FULL")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """BEGIN IMMEDIATE: takes the write lock up front (no upgrade deadlocks)."""
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")

    def initialize(self) -> None:
        with self._init_lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.connection() as conn:
                mode = conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
                if str(mode).lower() != "wal":  # pragma: no cover - filesystem without WAL
                    raise RuntimeError("SQLite WAL mode is not available on this filesystem.")
                conn.executescript(_SCHEMA)
                conn.execute(
                    "INSERT OR IGNORE INTO meta (key, value) VALUES ('schema_version', ?)",
                    (SCHEMA_VERSION,),
                )

    def pragmas(self) -> dict[str, Any]:
        with self.connection() as conn:
            return {
                name: conn.execute(f"PRAGMA {name}").fetchone()[0]
                for name in ("journal_mode", "synchronous", "busy_timeout", "foreign_keys")
            }

    # ------------------------------------------------------------ meta (identity)

    def get_meta(self, key: str) -> str | None:
        with self.connection() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
            return None if row is None else str(row[0])

    def set_meta(self, key: str, value: str) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    # ------------------------------------------------------------ items

    @staticmethod
    def record_event(
        conn: sqlite3.Connection, item_id: str, from_state: str | None, to_state: str,
        code: str | None = None,
    ) -> None:  # fmt: skip
        conn.execute(
            "INSERT INTO item_events (item_id, at, from_state, to_state, code) "
            "VALUES (?, ?, ?, ?, ?)",
            (item_id, ts(now_utc()), from_state, to_state, code),
        )

    @staticmethod
    def insert(conn: sqlite3.Connection, values: dict[str, Any]) -> None:
        now = ts(now_utc())
        row = {"created_at": now, "updated_at": now, **values}
        columns = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        conn.execute(f"INSERT INTO items ({columns}) VALUES ({marks})", tuple(row.values()))  # noqa: S608
        SpoolDatabase.record_event(
            conn, row["id"], None, str(row["state"]), row.get("quarantine_reason")
        )

    @staticmethod
    def transition(
        conn: sqlite3.Connection,
        item_id: str,
        to_state: State,
        *,
        expected: tuple[State, ...] | None = None,
        code: str | None = None,
        **values: Any,
    ) -> bool:
        """Conditional state change; False when the row is not in an `expected` state."""
        current = conn.execute("SELECT state FROM items WHERE id = ?", (item_id,)).fetchone()
        if current is None or (expected is not None and current[0] not in expected):
            return False
        assignments = {"state": str(to_state), "updated_at": ts(now_utc()), **values}
        sql = ", ".join(f"{column} = ?" for column in assignments)
        conn.execute(
            f"UPDATE items SET {sql} WHERE id = ?",  # noqa: S608 - column names are ours
            (*assignments.values(), item_id),
        )
        SpoolDatabase.record_event(conn, item_id, str(current[0]), str(to_state), code)
        return True

    def get(self, item_id: str) -> Item | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
            return None if row is None else Item.from_row(row)

    def all_items(self) -> list[Item]:
        with self.connection() as conn:
            return [
                Item.from_row(r) for r in conn.execute("SELECT * FROM items ORDER BY created_at")
            ]

    def find_live_by_sop(self, conn: sqlite3.Connection, sop_instance_uid: str) -> Item | None:
        row = conn.execute(
            "SELECT * FROM items WHERE sop_instance_uid = ? "
            "AND state NOT IN ('QUARANTINED', 'ABORTED')",
            (sop_instance_uid,),
        ).fetchone()
        return None if row is None else Item.from_row(row)

    def find_quarantined_by_sha(self, conn: sqlite3.Connection, sha256: str) -> Item | None:
        row = conn.execute(
            "SELECT * FROM items WHERE sha256 = ? AND state = 'QUARANTINED' LIMIT 1", (sha256,)
        ).fetchone()
        return None if row is None else Item.from_row(row)

    def due_items(self, now: datetime, limit: int) -> list[Item]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM items WHERE state = 'STORED' "
                "OR (state = 'RETRY' AND next_attempt_at <= ?) "
                "ORDER BY created_at LIMIT ?",
                (ts(now), limit),
            )
            return [Item.from_row(r) for r in rows]

    def next_due_at(self) -> datetime | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT min(next_attempt_at) FROM items WHERE state = 'RETRY'"
            ).fetchone()
            return parse_ts(row[0]) if row and row[0] else None

    def item_events(self, item_id: str) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT from_state, to_state, code FROM item_events WHERE item_id = ? ORDER BY id",
                (item_id,),
            )
            return [dict(r) for r in rows]

    def metrics(self) -> dict[str, Any]:
        with self.connection() as conn:
            counts = {
                str(r["state"]): int(r["n"])
                for r in conn.execute("SELECT state, count(*) AS n FROM items GROUP BY state")
            }
            row = conn.execute(
                "SELECT coalesce(sum(size_bytes), 0) AS bytes, min(stored_at) AS oldest "
                "FROM items WHERE state IN ('STORED', 'UPLOADING', 'RETRY')"
            ).fetchone()
            spool = conn.execute(
                "SELECT coalesce(sum(size_bytes), 0) FROM items "
                "WHERE state NOT IN ('PURGED', 'ABORTED')"
            ).fetchone()[0]
        oldest = parse_ts(row["oldest"])
        return {
            "items_by_state": counts,
            "spool_item_count": sum(v for k, v in counts.items() if k not in {"PURGED", "ABORTED"}),
            "spool_bytes": int(spool),
            "unsynced_bytes": int(row["bytes"]),
            "oldest_unsynced_age_seconds": (
                round((now_utc() - oldest).total_seconds(), 1) if oldest else None
            ),
        }
