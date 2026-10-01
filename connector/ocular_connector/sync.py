"""Outbound sync worker: STORED/RETRY → UPLOADING → SYNCED | RETRY | QUARANTINED.

* One background thread; it sleeps on an Event (woken by a new C-STORE or by the
  next backoff deadline) — never a busy loop.
* Retry: exponential backoff with jitter ("equal jitter": uniform in
  [delay/2, delay]), delay = min(max, base · 2^(attempt-1)).
  CONNECTOR_SYNC_MAX_ATTEMPTS=0 (default) never gives up: offline-first. A
  positive limit quarantines the item (reason sync_attempts_exhausted) — still
  never deleted.
* Before each upload the local file is re-hashed: a corrupted/missing spool
  file is quarantined instead of being sent.
* Cloud state (connected/degraded) is informational: it never blocks C-STORE.
* Retention: only SYNCED items older than CONNECTOR_RETENTION_DAYS are removed
  from disk (row kept as PURGED). Nothing else is ever deleted.
"""

from __future__ import annotations

import random
import shutil
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import httpx

from ocular_connector.config import ConnectorSettings
from ocular_connector.durable import sha256_file
from ocular_connector.gateway_client import GatewayClient, NoCredentials, UploadResult, Verdict
from ocular_connector.logs import get_logger, set_identity
from ocular_connector.receiver import short
from ocular_connector.spooldb import Item, SpoolDatabase, State, now_utc, ts

logger = get_logger(__name__)

RETENTION_CHECK_INTERVAL = timedelta(hours=1)


def backoff_seconds(
    attempt: int, *, base: float, maximum: float, rng: random.Random | None = None
) -> float:
    """Delay before retry number `attempt` (1-based), with equal jitter."""
    delay = min(maximum, base * (2 ** max(0, attempt - 1)))
    return (rng or random).uniform(delay / 2, delay)  # jitter, not crypto


@dataclass
class CloudStatus:
    """Informational only — a degraded cloud never makes the connector unready."""

    state: str = "unknown"  # unknown | connected | degraded
    last_error_code: str | None = None
    last_success_at: str | None = None
    last_attempt_at: str | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def ok(self) -> None:
        with self._lock:
            now = ts(now_utc())
            self.state, self.last_error_code = "connected", None
            self.last_success_at = self.last_attempt_at = now

    def degraded(self, code: str) -> None:
        with self._lock:
            self.state, self.last_error_code = "degraded", code
            self.last_attempt_at = ts(now_utc())

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "state": self.state,
                "last_error_code": self.last_error_code,
                "last_success_at": self.last_success_at,
                "last_attempt_at": self.last_attempt_at,
            }


class SyncWorker:
    def __init__(
        self,
        settings: ConnectorSettings,
        db: SpoolDatabase,
        client: GatewayClient,
        *,
        rng: random.Random | None = None,
    ) -> None:
        self.settings = settings
        self.db = db
        self.client = client
        self.cloud = CloudStatus()
        self._rng = rng or random.Random()  # noqa: S311
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._next_retention = now_utc()

    # ------------------------------------------------------------ lifecycle

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="ocular-sync", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 10.0) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout)
        self.client.close()

    def wake(self) -> None:
        self._wake.set()

    def _run(self) -> None:
        logger.info("sync.worker.started", extra={"event": "sync.worker.started"})
        while not self._stop.is_set():
            try:
                processed = self.run_once()
                self.apply_retention()
            except Exception:  # the worker must survive anything; state is in SQLite
                logger.exception("sync.worker.error", extra={"event": "sync.worker.error"})
                processed = 0
            if processed:
                continue
            self._wake.wait(self._sleep_seconds())
            self._wake.clear()
        logger.info("sync.worker.stopped", extra={"event": "sync.worker.stopped"})

    def _sleep_seconds(self) -> float:
        poll = self.settings.connector_sync_poll_seconds
        next_due = self.db.next_due_at()
        if next_due is None:
            return poll
        return max(0.05, min(poll, (next_due - now_utc()).total_seconds()))

    # ------------------------------------------------------------ one pass

    def ensure_identity(self) -> bool:
        if self.db.get_meta("organization_id") and self.db.get_meta("connector_id"):
            set_identity(
                connector_id=self.db.get_meta("connector_id"),
                organization_id=self.db.get_meta("organization_id"),
            )
            return True
        try:
            identity = self.client.identify()
        except NoCredentials:
            self.cloud.degraded("NO_CREDENTIALS")
            return False
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            code = (
                f"HTTP_{exc.response.status_code}"
                if isinstance(exc, httpx.HTTPStatusError)
                else f"GATEWAY_UNREACHABLE:{type(exc).__name__}"
            )
            self.cloud.degraded(code)
            return False
        self.db.set_meta("organization_id", identity.organization_id)
        self.db.set_meta("connector_id", identity.connector_id)
        set_identity(connector_id=identity.connector_id, organization_id=identity.organization_id)
        logger.info("sync.identity.resolved", extra={"event": "sync.identity.resolved"})
        return True

    def run_once(self) -> int:
        """Upload every due item once. Returns how many were attempted."""
        due = self.db.due_items(now_utc(), self.settings.connector_sync_batch_size)
        if not due:
            return 0
        if not self.ensure_identity():
            # offline / no credentials: push everything due into backoff
            for item in due:
                self._retry(
                    item,
                    self.cloud.last_error_code or "IDENTITY_UNAVAILABLE",
                    None,
                    attempt=item.attempt_count + 1,
                )
            return 0
        for item in due:
            if self._stop.is_set():
                break
            self._sync_item(item)
        return len(due)

    def _sync_item(self, item: Item) -> None:
        with self.db.transaction() as conn:
            claimed = self.db.transition(
                conn, item.id, State.UPLOADING, expected=(State.STORED, State.RETRY),
                attempt_count=item.attempt_count + 1,
            )  # fmt: skip
        if not claimed:
            return
        path = self.settings.connector_data_dir / item.local_path
        log = {"item_id": item.id, "attempt": item.attempt_count + 1,
               "sop_instance_uid": item.sop_instance_uid}  # fmt: skip
        if not path.is_file():
            self._quarantine(item, "file_missing")
            return
        if item.sha256 is None or sha256_file(path) != item.sha256:
            self._quarantine(item, "checksum_mismatch")
            return
        assert item.size_bytes is not None  # noqa: S101 - set when STORED
        result = self.client.upload(
            path, sha256=item.sha256, size_bytes=item.size_bytes, correlation_id=item.id
        )
        if result.verdict is Verdict.SYNCED:
            self._synced(item, result)
            logger.info(
                "sync.item.synced",
                extra={"event": "sync.item.synced", "duplicated": result.duplicated,
                       "sha256": short(item.sha256), **log},
            )  # fmt: skip
        elif result.verdict is Verdict.QUARANTINE:
            self.cloud.ok()  # the Gateway answered: the cloud is reachable
            self._quarantine(item, f"gateway:{result.code}")
        else:
            self._retry(item, result.code, result.http_status, attempt=item.attempt_count + 1)

    # ------------------------------------------------------------ transitions

    def _synced(self, item: Item, result: UploadResult) -> None:
        self.cloud.ok()
        with self.db.transaction() as conn:
            self.db.transition(
                conn, item.id, State.SYNCED, expected=(State.UPLOADING,),
                code="duplicate" if result.duplicated else "stored",
                synced_at=ts(now_utc()), last_error_code=None, next_attempt_at=None,
                remote_instance_id=result.remote_instance_id,
                organization_id=self.db.get_meta("organization_id"),
                connector_id=self.db.get_meta("connector_id"),
            )  # fmt: skip

    def _retry(
        self, item: Item, code: str, http_status: int | None, *, attempt: int | None = None
    ) -> None:
        self.cloud.degraded(code)
        attempt = attempt if attempt is not None else item.attempt_count
        limit = self.settings.connector_sync_max_attempts
        if limit and attempt >= limit:
            self._quarantine(item, "sync_attempts_exhausted")
            return
        delay = backoff_seconds(
            max(1, attempt),
            base=self.settings.connector_sync_backoff_base_seconds,
            maximum=self.settings.connector_sync_backoff_max_seconds,
            rng=self._rng,
        )
        next_at = now_utc() + timedelta(seconds=delay)
        with self.db.transaction() as conn:
            self.db.transition(
                conn, item.id, State.RETRY, expected=(State.UPLOADING, State.STORED, State.RETRY),
                code=code, last_error_code=code, next_attempt_at=ts(next_at),
                attempt_count=attempt,
            )  # fmt: skip
        logger.warning(
            "sync.item.retry",
            extra={"event": "sync.item.retry", "item_id": item.id, "attempt": attempt,
                   "error_code": code, "http_status": http_status,
                   "retry_in_seconds": round(delay, 2)},
        )  # fmt: skip

    def _quarantine(self, item: Item, reason: str) -> None:
        with self.db.transaction() as conn:
            self.db.transition(
                conn, item.id, State.QUARANTINED, code=reason, quarantine_reason=reason,
                last_error_code=reason, next_attempt_at=None,
            )  # fmt: skip
        logger.warning(
            "sync.item.quarantined",
            extra={"event": "sync.item.quarantined", "item_id": item.id, "reason": reason},
        )

    # ------------------------------------------------------------ retention

    def apply_retention(self, *, force: bool = False) -> int:
        days = self.settings.connector_retention_days
        if days is None or (not force and now_utc() < self._next_retention):
            return 0
        self._next_retention = now_utc() + RETENTION_CHECK_INTERVAL
        return purge_expired(self.settings, self.db, now_utc() - timedelta(days=days))


def purge_expired(settings: ConnectorSettings, db: SpoolDatabase, synced_before: datetime) -> int:
    """Delete originals ONLY for SYNCED items synced before the cutoff."""
    purged = 0
    for item in db.all_items():
        if item.state is not State.SYNCED or item.synced_at is None:
            continue
        if item.synced_at >= ts(synced_before):
            continue
        with db.transaction() as conn:
            if not db.transition(conn, item.id, State.PURGED, expected=(State.SYNCED,),
                                 code="retention_expired", purged_at=ts(now_utc())):  # fmt: skip
                continue
        directory = (settings.connector_data_dir / item.local_path).parent
        shutil.rmtree(directory, ignore_errors=True)
        purged += 1
    if purged:
        logger.info("retention.purged", extra={"event": "retention.purged", "count": purged})
    return purged
