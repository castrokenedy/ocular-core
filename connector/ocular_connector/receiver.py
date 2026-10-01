"""C-STORE persistence: nothing is acknowledged before it is durable on local disk.

Order for a new instance (each step must succeed before the next):

    1. size / free-disk guard                        (else 0xA700 Out of Resources)
    2. parse + validate the received bytes           (else quarantine copy + 0xC000)
    3. SHA-256 of the exact Part 10 bytes to spool
    4. local idempotency, under the SQLite write lock:
         same SOP + same SHA-256  → 0x0000, no new copy
         same SOP + other SHA-256 → durable QUARANTINE copy, first original untouched
         new                      → row RECEIVING (intent, committed)
    5. temp file → write → flush → fsync → atomic rename → fsync(dir)
    6. row STORED (commit with synchronous=FULL)
    7. return 0x0000                                  ← the ONLY path to Success

Any failure in 5-6 → the row becomes ABORTED, the partial file is removed and a
failure status is returned; the modality keeps its copy and retries. The cloud
is never involved: the ACK depends only on local durability.

Status codes (DICOM PS3.4 Annex B / PS3.7 Annex C):
    0x0000  Success
    0xA700  Refused: Out of Resources (free disk under threshold, ENOSPC, too large)
    0xC000  Error: Cannot Understand (invalid/unparsable DICOM, UID problems)
    0x0110  Processing Failure (any other local persistence error)
"""

from __future__ import annotations

import errno
import hashlib
import shutil
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ocular_connector.config import ConnectorSettings
from ocular_connector.durable import write_durable
from ocular_connector.intake import InvalidPayload, ReceivedInstance, inspect_payload
from ocular_connector.logs import get_logger
from ocular_connector.spooldb import SpoolDatabase, State, now_utc, ts

logger = get_logger(__name__)

SUCCESS = 0x0000
OUT_OF_RESOURCES = 0xA700
CANNOT_UNDERSTAND = 0xC000
PROCESSING_FAILURE = 0x0110

ORIGINAL_NAME = "original.dcm"


@dataclass(frozen=True, slots=True)
class StoreResult:
    status: int
    outcome: str  # stored | duplicate | quarantined | refused_disk | invalid | failed
    item_id: str | None = None
    code: str | None = None


def short(sha256: str) -> str:
    return sha256[:16]


class StoreService:
    def __init__(
        self,
        settings: ConnectorSettings,
        db: SpoolDatabase,
        *,
        on_stored: Callable[[], None] | None = None,
        free_disk_bytes: Callable[[Path], int] | None = None,
    ) -> None:
        self.settings = settings
        self.db = db
        self._on_stored = on_stored or (lambda: None)
        self._free_disk = free_disk_bytes or (lambda path: shutil.disk_usage(path).free)
        self.disk_low = threading.Event()

    # ------------------------------------------------------------ public

    def free_disk_ok(self, incoming_bytes: int = 0) -> bool:
        free = self._free_disk(self.settings.connector_data_dir)
        ok = free - incoming_bytes >= self.settings.connector_min_free_disk_bytes
        if ok:
            self.disk_low.clear()
        else:
            self.disk_low.set()
        return ok

    def store(
        self, part10: bytes, *, affected_sop_instance_uid: str | None, calling_ae_title: str | None
    ) -> StoreResult:
        size = len(part10)
        if size > self.settings.connector_max_instance_bytes:
            logger.warning(
                "dicom.store.refused",
                extra={"event": "dicom.store.refused", "reason": "too_large", "size_bytes": size},
            )
            return StoreResult(OUT_OF_RESOURCES, "refused_disk", code="TOO_LARGE")
        if not self.free_disk_ok(size):
            logger.error(
                "dicom.store.refused",
                extra={"event": "dicom.store.refused", "reason": "disk_below_threshold"},
            )
            return StoreResult(OUT_OF_RESOURCES, "refused_disk", code="DISK_BELOW_THRESHOLD")

        sha256 = hashlib.sha256(part10).hexdigest()
        try:
            instance = inspect_payload(part10, affected_sop_instance_uid)
        except InvalidPayload as exc:
            item_id = self._quarantine(
                part10, sha256, None, calling_ae_title, f"invalid:{exc.code}"
            )
            logger.warning(
                "dicom.store.invalid",
                extra={"event": "dicom.store.invalid", "code": exc.code, "item_id": item_id},
            )
            return StoreResult(CANNOT_UNDERSTAND, "invalid", item_id, exc.code)

        try:
            return self._store_valid(part10, sha256, instance, calling_ae_title)
        except OSError as exc:
            status = OUT_OF_RESOURCES if exc.errno == errno.ENOSPC else PROCESSING_FAILURE
            logger.error(
                "dicom.store.failed",
                extra={"event": "dicom.store.failed", "error_type": type(exc).__name__},
            )
            return StoreResult(status, "failed", code=type(exc).__name__)
        except sqlite3.Error as exc:
            logger.error(
                "dicom.store.failed",
                extra={"event": "dicom.store.failed", "error_type": type(exc).__name__},
            )
            return StoreResult(PROCESSING_FAILURE, "failed", code=type(exc).__name__)

    # ------------------------------------------------------------ internals

    def _store_valid(
        self, part10: bytes, sha256: str, instance: ReceivedInstance, calling_ae: str | None
    ) -> StoreResult:
        log = {
            "sop_instance_uid": instance.sop_instance_uid,
            "sha256": short(sha256),
            "calling_ae_title": calling_ae,
        }
        deadline = time.monotonic() + self.settings.connector_dimse_timeout_seconds
        while True:
            claim = self._claim(sha256, len(part10), instance, calling_ae)
            if claim.kind != "in_progress":
                break
            if time.monotonic() > deadline:  # the other writer is stuck: let the sender retry
                return StoreResult(PROCESSING_FAILURE, "failed", code="CONCURRENT_WRITE_TIMEOUT")
            time.sleep(0.05)  # another association is writing the same SOP

        if claim.kind == "duplicate":
            logger.info(
                "dicom.store.duplicate",
                extra={"event": "dicom.store.duplicate", "item_id": claim.item_id, **log},
            )
            return StoreResult(SUCCESS, "duplicate", claim.item_id)
        if claim.kind == "conflict":
            item_id = self._quarantine(
                part10, sha256, instance, calling_ae, "sop_checksum_conflict"
            )
            logger.warning(
                "dicom.store.conflict_quarantined",
                extra={
                    "event": "dicom.store.conflict_quarantined",
                    "item_id": item_id,
                    "existing_item_id": claim.item_id,
                    **log,
                },
            )
            return StoreResult(SUCCESS, "quarantined", item_id, "SOP_CHECKSUM_CONFLICT")

        item_id = claim.item_id
        final = self.settings.connector_data_dir / self._relative(item_id, quarantine=False)
        try:
            write_durable(final, part10)
            with self.db.transaction() as conn:
                self.db.transition(
                    conn, item_id, State.STORED, expected=(State.RECEIVING,),
                    stored_at=ts(now_utc()), next_attempt_at=None,
                )  # fmt: skip
        except BaseException:
            self._abort(item_id, final)
            raise
        logger.info(
            "dicom.store.stored",
            extra={
                "event": "dicom.store.stored",
                "item_id": item_id,
                "size_bytes": len(part10),
                **log,
            },
        )
        self._on_stored()
        return StoreResult(SUCCESS, "stored", item_id)

    @dataclass(frozen=True, slots=True)
    class _Claim:
        kind: str  # new | duplicate | conflict | in_progress
        item_id: str

    def _claim(
        self, sha256: str, size: int, instance: ReceivedInstance, calling_ae: str | None
    ) -> StoreService._Claim:
        with self.db.transaction() as conn:
            existing = self.db.find_live_by_sop(conn, instance.sop_instance_uid)
            if existing is not None:
                if existing.sha256 != sha256:
                    return self._Claim("conflict", existing.id)
                if existing.state is State.RECEIVING:
                    return self._Claim("in_progress", existing.id)
                return self._Claim("duplicate", existing.id)
            item_id = str(uuid.uuid4())
            self.db.insert(conn, self._row(item_id, sha256, size, instance, calling_ae,
                                           State.RECEIVING, quarantine=False))  # fmt: skip
            return self._Claim("new", item_id)

    def _row(
        self,
        item_id: str,
        sha256: str,
        size: int | None,
        instance: ReceivedInstance | None,
        calling_ae: str | None,
        state: State,
        *,
        quarantine: bool,
        reason: str | None = None,
    ) -> dict[str, object]:
        return {
            "id": item_id,
            "organization_id": self.db.get_meta("organization_id"),
            "connector_id": self.db.get_meta("connector_id"),
            "local_path": self._relative(item_id, quarantine=quarantine),
            "sha256": sha256,
            "size_bytes": size,
            "study_instance_uid": instance.study_instance_uid if instance else None,
            "series_instance_uid": instance.series_instance_uid if instance else None,
            "sop_instance_uid": instance.sop_instance_uid if instance else None,
            "sop_class_uid": instance.sop_class_uid if instance else None,
            "transfer_syntax_uid": instance.transfer_syntax_uid if instance else None,
            "calling_ae_title": calling_ae,
            "state": str(state),
            "quarantine_reason": reason,
        }

    @staticmethod
    def _relative(item_id: str, *, quarantine: bool) -> str:
        # Only an internal UUID: no patient name/id, no UID, no file name from the sender.
        return f"{'quarantine' if quarantine else 'spool'}/{item_id}/{ORIGINAL_NAME}"

    def _abort(self, item_id: str, final: Path) -> None:
        """The ACK was not sent: drop the unacknowledged partial state."""
        try:
            with self.db.transaction() as conn:
                self.db.transition(
                    conn, item_id, State.ABORTED, expected=(State.RECEIVING,), code="write_failed"
                )
            final.unlink(missing_ok=True)
        except Exception:  # recovery will reconcile on next start
            logger.error("dicom.store.abort_failed", extra={"event": "dicom.store.abort_failed"})

    def _quarantine(
        self,
        part10: bytes,
        sha256: str,
        instance: ReceivedInstance | None,
        calling_ae: str | None,
        reason: str,
    ) -> str:
        """Durable copy under quarantine/ (never overwrites, deduplicated by SHA-256)."""
        with self.db.transaction() as conn:
            existing = self.db.find_quarantined_by_sha(conn, sha256)
            if existing is not None:
                return existing.id
            item_id = str(uuid.uuid4())
            final = self.settings.connector_data_dir / self._relative(item_id, quarantine=True)
            write_durable(final, part10)
            self.db.insert(conn, self._row(item_id, sha256, len(part10), instance, calling_ae,
                                           State.QUARANTINED, quarantine=True, reason=reason)
                           | {"stored_at": ts(now_utc())})  # fmt: skip
            return item_id
