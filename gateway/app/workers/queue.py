"""Job queue for imaging processing.

`JobQueue` is the seam that lets PostgreSQL polling be replaced by SQS later
without touching the processing code (claim ≈ ReceiveMessage + visibility
timeout, complete ≈ DeleteMessage, retry ≈ ChangeMessageVisibility).

PostgresJobQueue — vocabulary kept from processing_jobs (Sprint 04A/04B):
    queued    (PENDING)     waiting
    running   (PROCESSING)  claimed; worker_id + lease_expires_at set
    retrying  (RETRY)       waiting for next_attempt_at
    succeeded (COMPLETED)   done (including UNSUPPORTED instances: nothing to retry)
    failed    (FAILED)      deterministic failure or attempts exhausted

Claim is one statement: UPDATE ... WHERE id = (SELECT ... FOR UPDATE SKIP LOCKED
LIMIT 1) — two workers can never claim the same job. A job whose lease expired
(worker killed) is claimable again; attempts counts every claim. Completion,
retry and failure only apply if the caller still holds the lease (worker_id), so
a worker that lost its lease cannot overwrite the new owner's outcome.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.processing.jobs import JobStatus, JobType

IMAGING_ENTITY = "imaging_instance"
IMAGING_JOB_TYPE = JobType.DICOM_VALIDATION.value  # created by DicomIngestionService


@dataclass(frozen=True, slots=True)
class ClaimedJob:
    id: uuid.UUID
    organization_id: uuid.UUID
    instance_id: uuid.UUID
    attempts: int
    max_attempts: int
    correlation_id: str | None
    pipeline_version: int | None


class JobQueue(Protocol):
    async def claim(self, worker_id: str, lease_seconds: int) -> ClaimedJob | None: ...

    async def extend_lease(self, job_id: uuid.UUID, worker_id: str, lease_seconds: int) -> bool: ...

    async def complete(self, job_id: uuid.UUID, worker_id: str) -> bool: ...

    async def retry(
        self, job_id: uuid.UUID, worker_id: str, error_code: str, delay_seconds: float
    ) -> bool: ...

    async def fail(self, job_id: uuid.UUID, worker_id: str, error_code: str) -> bool: ...


_CLAIM = text(
    """
    UPDATE processing_jobs AS j
       SET status = 'running',
           worker_id = :worker_id,
           lease_expires_at = now() + make_interval(secs => :lease),
           attempts = j.attempts + 1,
           started_at = coalesce(j.started_at, now()),
           updated_at = now()
     WHERE j.id = (
           SELECT id FROM processing_jobs
            WHERE entity_type = :entity AND type = :type
              AND (   (status IN ('queued', 'retrying')
                       AND (next_attempt_at IS NULL OR next_attempt_at <= now()))
                   OR (status = 'running' AND lease_expires_at < now()))
            ORDER BY priority DESC, created_at
            LIMIT 1
            FOR UPDATE SKIP LOCKED)
    RETURNING j.id, j.organization_id, j.entity_id, j.attempts, j.max_attempts,
              j.correlation_id, j.pipeline_version
    """
)


class PostgresJobQueue:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessionmaker

    async def claim(self, worker_id: str, lease_seconds: int) -> ClaimedJob | None:
        async with self._sessions() as session:
            row = (
                await session.execute(
                    _CLAIM,
                    {
                        "worker_id": worker_id,
                        "lease": lease_seconds,
                        "entity": IMAGING_ENTITY,
                        "type": IMAGING_JOB_TYPE,
                    },
                )
            ).first()
            await session.commit()
        if row is None:
            return None
        return ClaimedJob(
            row.id,
            row.organization_id,
            row.entity_id,
            row.attempts,
            row.max_attempts,
            row.correlation_id,
            row.pipeline_version,
        )

    async def _update(self, job_id: uuid.UUID, worker_id: str, sets: str, **params: object) -> bool:
        async with self._sessions() as session:
            result = await session.execute(
                text(
                    f"UPDATE processing_jobs SET {sets}, updated_at = now() "  # noqa: S608
                    "WHERE id = :id AND worker_id = :worker_id AND status = 'running' "
                    "RETURNING id"
                ),
                {"id": job_id, "worker_id": worker_id, **params},
            )
            changed = result.first() is not None
            await session.commit()
        return changed

    async def extend_lease(self, job_id: uuid.UUID, worker_id: str, lease_seconds: int) -> bool:
        return await self._update(
            job_id,
            worker_id,
            "lease_expires_at = now() + make_interval(secs => :lease)",
            lease=lease_seconds,
        )

    async def complete(self, job_id: uuid.UUID, worker_id: str) -> bool:
        return await self._update(
            job_id,
            worker_id,
            f"status = '{JobStatus.SUCCEEDED.value}', completed_at = now(), "
            "lease_expires_at = NULL, error = NULL, last_error_code = NULL",
        )

    async def retry(
        self, job_id: uuid.UUID, worker_id: str, error_code: str, delay_seconds: float
    ) -> bool:
        return await self._update(
            job_id,
            worker_id,
            f"status = '{JobStatus.RETRYING.value}', lease_expires_at = NULL, "
            "next_attempt_at = now() + make_interval(secs => :delay), "
            "last_error_code = :code, error = :code",
            delay=delay_seconds,
            code=error_code,
        )

    async def fail(self, job_id: uuid.UUID, worker_id: str, error_code: str) -> bool:
        return await self._update(
            job_id,
            worker_id,
            f"status = '{JobStatus.FAILED.value}', completed_at = now(), lease_expires_at = NULL, "
            "last_error_code = :code, error = :code",
            code=error_code,
        )


async def enqueue_missing_imaging_jobs(
    session: AsyncSession,
    *,
    pipeline_version: int,
    max_attempts: int,
    organization_id: uuid.UUID | None = None,
    limit: int = 1000,
) -> int:
    """Backfill: one job per stored instance and pipeline version (unique index
    ux_processing_jobs_imaging → idempotent and race-free). Returns jobs created."""
    result = await session.execute(
        text(
            """
            INSERT INTO processing_jobs (id, organization_id, type, entity_type, entity_id,
                                         status, attempts, max_attempts, priority,
                                         pipeline_version, metadata, created_at)
            SELECT gen_random_uuid(), i.organization_id, :type, :entity, i.id,
                   'queued', 0, :max_attempts, 0, :version,
                   jsonb_build_object('trigger', 'backfill'), now()
              FROM imaging_instances i
             WHERE i.storage_status = 'stored'
               AND (CAST(:org AS uuid) IS NULL OR i.organization_id = CAST(:org AS uuid))
               -- already processed by this pipeline version (e.g. via a pre-0006 job)
               AND NOT (i.processing_pipeline_version IS NOT DISTINCT FROM :version
                        AND i.processing_status IN ('READY', 'WARNING', 'FAILED', 'UNSUPPORTED'))
               AND NOT EXISTS (
                   SELECT 1 FROM processing_jobs j
                    WHERE j.entity_type = :entity AND j.entity_id = i.id AND j.type = :type
                      AND j.pipeline_version = :version)
             ORDER BY i.created_at
             LIMIT :limit
            ON CONFLICT DO NOTHING
            RETURNING id
            """
        ),
        {
            "type": IMAGING_JOB_TYPE,
            "entity": IMAGING_ENTITY,
            "max_attempts": max_attempts,
            "version": pipeline_version,
            "org": str(organization_id) if organization_id else None,
            "limit": limit,
        },
    )
    return len(result.all())


def lease_deadline(now: datetime, seconds: int) -> datetime:
    return now + timedelta(seconds=seconds)
