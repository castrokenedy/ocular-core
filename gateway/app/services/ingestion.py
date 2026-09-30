"""Ingestion use cases: create (idempotent), read (tenant-scoped), complete (ACK fast)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.context import current_correlation_id, current_request_id
from app.core.logging import get_logger
from app.domain.connectors.status import ConnectorContext
from app.domain.errors import IdempotencyConflict, InvalidRequest, SessionNotFound
from app.domain.ingestion.idempotency import (
    compute_request_fingerprint,
    normalize_idempotency_key,
)
from app.domain.ingestion.state_machine import IngestionStatus, ensure_transition
from app.domain.processing.jobs import JobPriority, JobStatus, JobType
from app.events.publisher import DomainEvent, EventPublisher
from app.models import IngestionSession, ProcessingJob
from app.repositories.audit import AuditLogRepository
from app.repositories.ingestion_sessions import IngestionSessionRepository
from app.repositories.processing_jobs import ProcessingJobRepository
from app.schemas.ingestion import CreateIngestionSessionRequest
from app.services.tenant import ensure_same_tenant

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class CreateSessionResult:
    session: IngestionSession
    duplicated: bool


@dataclass(frozen=True, slots=True)
class CompleteSessionResult:
    session: IngestionSession
    job: ProcessingJob
    replayed: bool


def _parse_session_id(raw: str) -> uuid.UUID:
    # A malformed id is reported exactly like a missing one (no oracle).
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise SessionNotFound() from None


def _event(
    ctx: ConnectorContext,
    event_type: str,
    aggregate_type: str,
    aggregate_id: uuid.UUID,
    **payload: object,
) -> DomainEvent:
    return DomainEvent(
        event_type=event_type,
        organization_id=ctx.organization_id,
        aggregate_type=aggregate_type,
        aggregate_id=str(aggregate_id),
        correlation_id=current_correlation_id(),
        causation_id=current_request_id(),
        payload=dict(payload),
    )


async def create_session(
    session: AsyncSession,
    events: EventPublisher,
    ctx: ConnectorContext,
    raw_idempotency_key: str | None,
    request: CreateIngestionSessionRequest,
) -> CreateSessionResult:
    idempotency_key = normalize_idempotency_key(raw_idempotency_key)
    if idempotency_key is None:
        raise InvalidRequest("Missing required Idempotency-Key header.")
    ensure_same_tenant(request.organizationId, ctx)

    org_id = uuid.UUID(ctx.organization_id)
    normalized = request.normalized()
    fingerprint = compute_request_fingerprint(ctx.connector_id, normalized)
    now = datetime.now(UTC)

    repo = IngestionSessionRepository(session)
    created = await repo.insert_if_absent(
        {
            "id": uuid.uuid4(),
            "organization_id": org_id,
            "connector_id": uuid.UUID(ctx.connector_id),
            "device_id": None,
            "status": IngestionStatus.CREATED.value,
            "idempotency_key": idempotency_key,
            "study_instance_uid": normalized["studyInstanceUID"],
            "expected_instances": normalized["expectedInstances"],
            "received_instances": 0,
            "started_at": now,
            "last_activity_at": now,
            "metadata_": {**normalized["metadata"], "source": normalized["source"]},
            "request_fingerprint": fingerprint,
        }
    )

    if created is not None:
        await events.publish(
            _event(
                ctx,
                "ingestion.session.created",
                "ingestion_session",
                created.id,
                idempotency_key=idempotency_key,
                study_instance_uid=created.study_instance_uid,
            )
        )
        AuditLogRepository(session).record(
            organization_id=org_id,
            action="ingestion.session.created",
            entity_type="ingestion_session",
            entity_id=created.id,
            metadata={"connector_id": ctx.connector_id, "correlation_id": current_correlation_id()},
        )
        await session.commit()
        logger.info(
            "ingestion.session.created",
            extra={"event": "ingestion.session.created", "session_id": str(created.id)},
        )
        return CreateSessionResult(session=created, duplicated=False)

    existing = await repo.get_by_idempotency_key(org_id, idempotency_key)
    if existing is None:
        # Conflict on some other unique constraint — same outcome as the TS adapter.
        logger.warning(
            "ingestion.session.conflict_without_match",
            extra={"event": "ingestion.session.conflict_without_match"},
        )
        raise IdempotencyConflict()

    if existing.request_fingerprint is not None and existing.request_fingerprint != fingerprint:
        logger.warning(
            "ingestion.session.idempotency_conflict",
            extra={
                "event": "ingestion.session.idempotency_conflict",
                "session_id": str(existing.id),
            },
        )
        raise IdempotencyConflict(
            "Idempotency-Key was already used with a different request payload."
        )
    if existing.request_fingerprint is None:
        # Session created by the legacy TS adapter: payload cannot be verified.
        logger.warning(
            "ingestion.session.duplicate_unverified",
            extra={
                "event": "ingestion.session.duplicate_unverified",
                "session_id": str(existing.id),
            },
        )

    await events.publish(
        _event(
            ctx,
            "ingestion.session.duplicate",
            "ingestion_session",
            existing.id,
            idempotency_key=idempotency_key,
        )
    )
    await session.commit()
    logger.info(
        "ingestion.session.duplicate",
        extra={"event": "ingestion.session.duplicate", "session_id": str(existing.id)},
    )
    return CreateSessionResult(session=existing, duplicated=True)


async def get_session(
    session: AsyncSession, ctx: ConnectorContext, raw_session_id: str
) -> IngestionSession:
    found = await IngestionSessionRepository(session).get_for_organization(
        uuid.UUID(ctx.organization_id), _parse_session_id(raw_session_id)
    )
    if found is None:
        raise SessionNotFound()
    return found


async def complete_session(
    session: AsyncSession,
    events: EventPublisher,
    ctx: ConnectorContext,
    raw_session_id: str,
    settings: Settings,
) -> CompleteSessionResult:
    """Idempotent completion: validate ownership + state, move to `processing`,
    enqueue exactly one `dicom_validation` job.

    `complete` is a one-shot declaration by the connector ("upload finished").
    Its effect is identified by the session's completion job:

      * job already exists → replay: return that job and the session's *current*
        status (processing/ready/completed/...) — no second job, no new events.
        Covers the lost-ACK retry and N concurrent completes.
      * no job, status == processing → legacy inconsistency (the TS adapter could
        leave a session in `processing` without a job): enqueue the missing job.
      * no job, otherwise → state machine; invalid states (completed, expired,
        ready, ...) still fail with 409 — they are not masked.

    Everything runs in ONE transaction with the session row locked
    (SELECT ... FOR UPDATE), so concurrent completes serialize: the first one
    creates the job, the others see it and replay. On error the request-scoped
    DB session is rolled back (app.api.dependencies.get_db_session).
    Reprocessing a failed session is NOT a connector `complete`; it will be a
    separate operation.
    """
    org_id = uuid.UUID(ctx.organization_id)
    row = await IngestionSessionRepository(session).get_for_organization(
        org_id, _parse_session_id(raw_session_id), for_update=True
    )
    if row is None:
        raise SessionNotFound()

    jobs = ProcessingJobRepository(session)
    existing_job = await jobs.find_completion_job(org_id, row.id)
    if existing_job is not None:
        await session.commit()  # release the row lock
        logger.info(
            "ingestion.session.complete_replayed",
            extra={
                "event": "ingestion.session.complete_replayed",
                "session_id": str(row.id),
                "processing_job_id": str(existing_job.id),
                "session_status": row.status,
            },
        )
        return CompleteSessionResult(session=row, job=existing_job, replayed=True)

    previous = row.status
    repaired = previous == IngestionStatus.PROCESSING.value
    if not repaired:
        target = ensure_transition(previous, IngestionStatus.PROCESSING)
        now = datetime.now(UTC)
        row.status = target.value
        row.last_activity_at = now
        row.updated_at = now
        await events.publish(
            _event(
                ctx,
                "ingestion.session.status_changed",
                "ingestion_session",
                row.id,
                **{"from": previous, "to": target.value, "status": target.value},
            )
        )

    correlation_id = current_correlation_id()
    job = await jobs.add(
        ProcessingJob(
            organization_id=org_id,
            type=JobType.DICOM_VALIDATION.value,
            entity_type="ingestion_session",
            entity_id=row.id,
            status=JobStatus.QUEUED.value,
            attempts=0,
            max_attempts=settings.processing_job_max_attempts,
            priority=JobPriority.NORMAL,
            correlation_id=correlation_id,
            metadata_={
                "connector_id": ctx.connector_id,
                "study_instance_uid": row.study_instance_uid,
                "correlation_id": correlation_id,
                "request_id": current_request_id(),
                "trigger": "ingestion.complete",
            },
        )
    )
    await events.publish(
        _event(
            ctx,
            "processing.job.created",
            "processing_job",
            job.id,
            type=job.type,
            entity_id=str(row.id),
        )
    )
    AuditLogRepository(session).record(
        organization_id=org_id,
        action="ingestion.session.completed",
        entity_type="ingestion_session",
        entity_id=row.id,
        metadata={
            "connector_id": ctx.connector_id,
            "processing_job_id": str(job.id),
            "correlation_id": correlation_id,
            "repaired_missing_job": repaired,
        },
    )
    await session.commit()
    logger.info(
        "ingestion.session.completed",
        extra={
            "event": "ingestion.session.completed",
            "session_id": str(row.id),
            "processing_job_id": str(job.id),
            "repaired_missing_job": repaired,
        },
    )
    return CompleteSessionResult(session=row, job=job, replayed=False)
