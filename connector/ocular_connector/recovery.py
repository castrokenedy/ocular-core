"""Startup reconciliation of SQLite and the filesystem (run before accepting DIMSE).

Memory is never trusted: after a kill, container restart, VM reboot or power loss
the connector rebuilds its view from disk.

    row RECEIVING + complete file          → verify (parse + size) → STORED
        (the write finished but the ACK may not have gone out; the sender may
         resend → local duplicate, no second copy)
    row RECEIVING + no file                → ABORTED (never acknowledged)
    row UPLOADING                          → STORED (upload interrupted; the
                                             Gateway is idempotent on SOP + SHA-256)
    row STORED/RETRY/UPLOADING/SYNCED:
        file missing                       → QUARANTINED file_missing (row kept)
        SHA-256 differs                    → QUARANTINED checksum_mismatch
    *.partial files                        → deleted (never acknowledged)
    file in spool/ without a row           → moved to quarantine/ + row
                                             QUARANTINED orphan_file (never deleted)

Nothing that may be the only copy of an acknowledged exam is ever deleted.
"""

from __future__ import annotations

import contextlib
import hashlib
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from ocular_connector.config import ConnectorSettings
from ocular_connector.durable import PARTIAL_SUFFIX, fsync_directory, sha256_file
from ocular_connector.intake import InvalidPayload, inspect_payload
from ocular_connector.logs import get_logger
from ocular_connector.spooldb import SpoolDatabase, State, now_utc, ts

logger = get_logger(__name__)


@dataclass
class RecoveryReport:
    requeued_uploads: int = 0
    completed_receiving: int = 0
    aborted_receiving: int = 0
    quarantined: dict[str, int] = field(default_factory=dict)
    partial_files_removed: int = 0
    orphans_quarantined: int = 0
    verified: int = 0

    def add_quarantine(self, reason: str) -> None:
        self.quarantined[reason] = self.quarantined.get(reason, 0) + 1


def _quarantine_row(
    db: SpoolDatabase, item_id: str, from_states: tuple[State, ...], reason: str
) -> None:
    with db.transaction() as conn:
        db.transition(conn, item_id, State.QUARANTINED, expected=from_states, code=reason,
                      quarantine_reason=reason)  # fmt: skip


def recover(settings: ConnectorSettings, db: SpoolDatabase) -> RecoveryReport:
    report = RecoveryReport()
    root = settings.connector_data_dir

    # 1. unacknowledged partial writes
    for base in (settings.spool_dir, settings.quarantine_dir):
        if base.exists():
            for partial in base.rglob(f"*{PARTIAL_SUFFIX}"):
                partial.unlink(missing_ok=True)
                report.partial_files_removed += 1

    known_paths: set[str] = set()
    for item in db.all_items():
        known_paths.add(item.local_path)
        path = root / item.local_path
        if item.state is State.RECEIVING:
            if path.is_file() and _complete(path, item.sop_instance_uid):
                with db.transaction() as conn:
                    db.transition(
                        conn, item.id, State.STORED, expected=(State.RECEIVING,),
                        code="recovered_after_crash", sha256=sha256_file(path),
                        size_bytes=path.stat().st_size, stored_at=ts(now_utc()),
                    )  # fmt: skip
                report.completed_receiving += 1
            else:
                with db.transaction() as conn:
                    db.transition(conn, item.id, State.ABORTED, expected=(State.RECEIVING,),
                                  code="incomplete_at_startup")  # fmt: skip
                path.unlink(missing_ok=True)
                report.aborted_receiving += 1
            continue
        if item.state in (State.STORED, State.RETRY, State.UPLOADING, State.SYNCED):
            if not path.is_file():
                _quarantine_row(db, item.id, (item.state,), "file_missing")
                report.add_quarantine("file_missing")
                continue
            if sha256_file(path) != item.sha256:
                _quarantine_row(db, item.id, (item.state,), "checksum_mismatch")
                report.add_quarantine("checksum_mismatch")
                continue
            report.verified += 1
            if item.state is State.UPLOADING:
                with db.transaction() as conn:
                    db.transition(conn, item.id, State.STORED, expected=(State.UPLOADING,),
                                  code="upload_interrupted")  # fmt: skip
                report.requeued_uploads += 1

    # 2. files nobody knows about (e.g. manual copies): keep them, flag them
    if settings.spool_dir.exists():
        for candidate in settings.spool_dir.glob("*/*"):
            relative = candidate.relative_to(root).as_posix()
            if candidate.is_file() and relative not in known_paths:
                _adopt_orphan(settings, db, candidate)
                report.orphans_quarantined += 1

    logger.info(
        "connector.recovery.finished",
        extra={
            "event": "connector.recovery.finished",
            "requeued_uploads": report.requeued_uploads,
            "completed_receiving": report.completed_receiving,
            "aborted_receiving": report.aborted_receiving,
            "quarantined": report.quarantined,
            "partial_files_removed": report.partial_files_removed,
            "orphans_quarantined": report.orphans_quarantined,
            "verified": report.verified,
        },
    )
    return report


def _complete(path: Path, sop_instance_uid: str | None) -> bool:
    try:
        inspect_payload(path.read_bytes(), sop_instance_uid)
    except (InvalidPayload, OSError):
        return False
    return True


def _adopt_orphan(settings: ConnectorSettings, db: SpoolDatabase, file: Path) -> None:
    item_id = str(uuid.uuid4())
    target_dir = settings.quarantine_dir / item_id
    target_dir.mkdir(parents=True, exist_ok=False)
    target = target_dir / "original.dcm"
    file.replace(target)  # atomic move, never copy-and-delete
    fsync_directory(target_dir)
    with db.transaction() as conn:
        db.insert(
            conn,
            {
                "id": item_id,
                "local_path": target.relative_to(settings.connector_data_dir).as_posix(),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "size_bytes": target.stat().st_size,
                "state": str(State.QUARANTINED),
                "quarantine_reason": "orphan_file",
                "stored_at": ts(now_utc()),
            },
        )
    with contextlib.suppress(OSError):
        file.parent.rmdir()  # only if now empty
