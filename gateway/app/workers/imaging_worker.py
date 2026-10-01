"""Imaging processing worker — a separate process from the HTTP gateway.

    loop: heartbeat → claim (lease) → process → complete | retry (backoff) | fail
          nothing to do → sleep IMAGING_WORKER_POLL_SECONDS (interruptible)

* Exactly-one ownership: PostgresJobQueue.claim (FOR UPDATE SKIP LOCKED).
* Crash recovery: the lease is renewed while a job runs; if the worker dies the
  lease expires and any worker re-claims the job (attempts + 1). Processing is
  idempotent, so a re-run never duplicates derivatives or events.
* Failure isolation: every job is wrapped; one bad instance marks its own job
  failed and the loop continues.
* Health: a row in imaging_workers (last_heartbeat_at, jobs_processed) — no HTTP
  server; `python -m app.worker healthcheck` checks it (Docker HEALTHCHECK).
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import random
import socket
import uuid
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.logging import get_logger
from app.imaging.vocabulary import PIPELINE_VERSION
from app.services.imaging_processing import ImagingProcessingService
from app.workers.queue import ClaimedJob, JobQueue

logger = get_logger(__name__)


def new_worker_id() -> str:
    return f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:6]}"


@dataclass
class WorkerConfig:
    poll_seconds: float = 2.0
    lease_seconds: int = 300
    heartbeat_seconds: float = 15.0
    retry_base_seconds: float = 10.0
    retry_max_seconds: float = 600.0


@dataclass
class WorkerStats:
    processed: int = 0
    succeeded: int = 0
    retried: int = 0
    failed: int = 0
    outcomes: list[str] = field(default_factory=list)


class ImagingWorker:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        queue: JobQueue,
        service: ImagingProcessingService,
        config: WorkerConfig | None = None,
        *,
        worker_id: str | None = None,
    ) -> None:
        self._sessions = sessionmaker
        self.queue = queue
        self.service = service
        self.config = config or WorkerConfig()
        self.worker_id = worker_id or new_worker_id()
        self.stats = WorkerStats()
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    # ------------------------------------------------------------ heartbeat

    async def heartbeat(self, status: str = "running") -> None:
        async with self._sessions() as session:
            await session.execute(
                text(
                    """
                    INSERT INTO imaging_workers (worker_id, hostname, pipeline_version, started_at,
                                                 last_heartbeat_at, jobs_processed, status)
                    VALUES (:id, :host, :version, now(), now(), :jobs, :status)
                    ON CONFLICT (worker_id) DO UPDATE
                       SET last_heartbeat_at = now(), jobs_processed = excluded.jobs_processed,
                           status = excluded.status
                    """
                ),
                {
                    "id": self.worker_id,
                    "host": socket.gethostname(),
                    "version": PIPELINE_VERSION,
                    "jobs": self.stats.processed,
                    "status": status,
                },
            )
            await session.commit()

    # ------------------------------------------------------------ one job

    def _backoff(self, attempts: int) -> float:
        delay = min(
            self.config.retry_max_seconds,
            self.config.retry_base_seconds * 2 ** max(0, attempts - 1),
        )
        return random.uniform(delay / 2, delay)  # noqa: S311 - jitter

    async def _keep_lease(self, job: ClaimedJob) -> None:
        interval = max(1.0, self.config.lease_seconds / 3)
        while True:
            await asyncio.sleep(interval)
            await self.queue.extend_lease(job.id, self.worker_id, self.config.lease_seconds)

    async def run_once(self) -> bool:
        """Claim and process at most one job. True if a job was handled."""
        job = await self.queue.claim(self.worker_id, self.config.lease_seconds)
        if job is None:
            return False
        log = {
            "event": "imaging.job",
            "job_id": str(job.id),
            "worker_id": self.worker_id,
            "organization_id": str(job.organization_id),
            "instance_id": str(job.instance_id),
            "attempt": job.attempts,
            "correlation_id": job.correlation_id,
            "pipeline_version": self.service.pipeline.version,
        }
        self.stats.processed += 1
        if job.attempts > job.max_attempts:
            await self.queue.fail(job.id, self.worker_id, "MAX_ATTEMPTS_EXCEEDED")
            self.stats.failed += 1
            logger.error("imaging.job.exhausted", extra=log | {"event": "imaging.job.exhausted"})
            return True
        keeper = asyncio.create_task(self._keep_lease(job))
        try:
            outcome = await self.service.process_instance(
                job.organization_id,
                job.instance_id,
                job_id=job.id,
                worker_id=self.worker_id,
                correlation_id=job.correlation_id,
                first_attempt=job.attempts == 1,
            )
        except Exception as exc:  # isolation: never let one job stop the loop
            logger.exception(
                "imaging.job.crashed",
                extra=log | {"event": "imaging.job.crashed", "error_type": type(exc).__name__},
            )
            await self.queue.retry(
                job.id, self.worker_id, "UNEXPECTED_ERROR", self._backoff(job.attempts)
            )
            self.stats.retried += 1
            return True
        finally:
            keeper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await keeper

        self.stats.outcomes.append(outcome.status.value)
        if outcome.retryable:
            delay = self._backoff(job.attempts)
            await self.queue.retry(job.id, self.worker_id, outcome.error_code or "RETRY", delay)
            self.stats.retried += 1
            logger.warning(
                "imaging.job.retry",
                extra=log
                | {
                    "event": "imaging.job.retry",
                    "error_code": outcome.error_code,
                    "retry_in_seconds": round(delay, 1),
                },
            )
        elif outcome.status.value == "FAILED":
            await self.queue.fail(job.id, self.worker_id, outcome.error_code or "FAILED")
            self.stats.failed += 1
        else:  # READY / WARNING / UNSUPPORTED: nothing left to retry
            await self.queue.complete(job.id, self.worker_id)
            self.stats.succeeded += 1
        return True

    # ------------------------------------------------------------ loop

    async def run(self, *, max_jobs: int | None = None) -> WorkerStats:
        logger.info(
            "imaging.worker.started",
            extra={
                "event": "imaging.worker.started",
                "worker_id": self.worker_id,
                "pipeline_version": self.service.pipeline.version,
            },
        )
        loop = asyncio.get_running_loop()
        last_beat = 0.0
        while not self._stop.is_set():
            if loop.time() - last_beat >= self.config.heartbeat_seconds:
                try:
                    await self.heartbeat()
                    last_beat = loop.time()
                except Exception:
                    logger.warning(
                        "imaging.worker.heartbeat_failed",
                        extra={"event": "imaging.worker.heartbeat_failed"},
                    )
            try:
                handled = await self.run_once()
            except Exception as exc:  # database down during claim: back off, keep going
                logger.warning(
                    "imaging.worker.claim_failed",
                    extra={
                        "event": "imaging.worker.claim_failed",
                        "error_type": type(exc).__name__,
                    },
                )
                handled = False
            if max_jobs is not None and self.stats.processed >= max_jobs:
                break
            if not handled:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stop.wait(), self.config.poll_seconds)
        with contextlib.suppress(Exception):
            await self.heartbeat("stopped")
        logger.info(
            "imaging.worker.stopped",
            extra={
                "event": "imaging.worker.stopped",
                "worker_id": self.worker_id,
                "processed": self.stats.processed,
            },
        )
        return self.stats
