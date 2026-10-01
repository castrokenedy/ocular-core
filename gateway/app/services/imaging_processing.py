"""ImagingProcessingService — one instance through the ocular-imaging pipeline.

    load instance (tenant context) → mark PROCESSING
    → download the ORIGINAL to a private temp file → verify its SHA-256
    → pipeline (thread; pure) → classification + WebP derivatives
    → put each derivative (write-once, deterministic key) → one transaction:
        INSERT derivatives ON CONFLICT DO NOTHING (provenance unique index)
        + instance processing_* columns + events (only for real changes)

Guarantees:
  * the original is only read (downloaded copy; the stored object is never written);
  * failures never touch the ImagingInstance row identity nor the original;
  * idempotent: same instance + source SHA-256 + type + pipeline/renderer version +
    frame never creates a second derivative; re-processing emits no duplicate events;
  * a new pipeline/renderer version writes new keys and new rows — old ones stay;
  * transient failures (storage/database) are retryable; deterministic ones are not.
No PHI in logs, events or error codes; signed URLs are never logged.
"""

from __future__ import annotations

import asyncio
import hashlib
import tempfile
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db_context import bind_db_context
from app.core.logging import get_logger
from app.events.database import DatabaseEventPublisher
from app.events.publisher import DomainEvent
from app.imaging.pipeline import DerivativeArtifact, ImagingPipeline, PipelineResult
from app.imaging.vocabulary import ProcessingStatus
from app.models import ImagingDerivative, ImagingInstance
from app.storage import (
    ObjectAlreadyExists,
    ObjectStorageProvider,
    StorageError,
    validate_object_key,
)

logger = get_logger(__name__)

TERMINAL_EVENTS = {
    ProcessingStatus.READY: "imaging.processing.completed",
    ProcessingStatus.WARNING: "imaging.processing.warning",
    ProcessingStatus.FAILED: "imaging.processing.failed",
    ProcessingStatus.UNSUPPORTED: "imaging.processing.unsupported",
}


@dataclass(frozen=True, slots=True)
class ProcessingOutcome:
    status: ProcessingStatus
    retryable: bool = False
    error_code: str | None = None
    derivatives_created: int = 0
    derivative_ids: tuple[uuid.UUID, ...] = ()


class ImagingProcessingService:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        storage: ObjectStorageProvider,
        pipeline: ImagingPipeline | None = None,
    ) -> None:
        self._sessions = sessionmaker
        self._storage = storage
        self.pipeline = pipeline or ImagingPipeline()

    def derivative_key(self, instance: ImagingInstance, artifact: DerivativeArtifact) -> str:
        assert instance.sha256  # noqa: S101 - stored instances always have one
        return validate_object_key(
            f"organizations/{instance.organization_id}/studies/{instance.study_id}"
            f"/series/{instance.series_id}/instances/{instance.id}/derivatives"
            f"/{self.pipeline.folder}/{instance.sha256[:16]}/{artifact.file_name}"
        )

    # ------------------------------------------------------------ entry point

    async def process_instance(
        self,
        organization_id: uuid.UUID,
        instance_id: uuid.UUID,
        *,
        job_id: uuid.UUID | None = None,
        worker_id: str | None = None,
        correlation_id: str | None = None,
        first_attempt: bool = True,
    ) -> ProcessingOutcome:
        log: dict[str, Any] = {
            "organization_id": str(organization_id),
            "instance_id": str(instance_id),
            "job_id": str(job_id) if job_id else None,
            "worker_id": worker_id,
            "pipeline_version": self.pipeline.version,
            "correlation_id": correlation_id,
        }
        try:
            instance = await self._start(
                organization_id, instance_id, first_attempt, correlation_id
            )
        except Exception as exc:  # database down: retry later
            logger.warning(
                "imaging.processing.db_error",
                extra={
                    "event": "imaging.processing.db_error",
                    "error_type": type(exc).__name__,
                    **log,
                },
            )
            return ProcessingOutcome(ProcessingStatus.PROCESSING, True, "DATABASE_UNAVAILABLE")
        if instance is None:
            return ProcessingOutcome(ProcessingStatus.FAILED, False, "INSTANCE_NOT_FOUND")
        log |= {"study_id": str(instance.study_id), "series_id": str(instance.series_id)}
        if instance.storage_status != "stored" or not instance.sha256:
            return ProcessingOutcome(ProcessingStatus.PROCESSING, True, "ORIGINAL_NOT_STORED")

        with tempfile.TemporaryDirectory(prefix="ocular-imaging-") as tmp:
            original = Path(tmp) / "original.dcm"
            try:
                found = await self._storage.download_to(instance.storage_path, original)
            except StorageError:
                return ProcessingOutcome(ProcessingStatus.PROCESSING, True, "STORAGE_UNAVAILABLE")
            if not found:
                result = PipelineResult(ProcessingStatus.FAILED, None, "ORIGINAL_MISSING")
            elif await asyncio.to_thread(_sha256, original) != instance.sha256:
                result = PipelineResult(ProcessingStatus.FAILED, None, "SOURCE_CHECKSUM_MISMATCH")
            else:
                result = await asyncio.to_thread(self.pipeline.process, original)

            keys: dict[int, str] = {}
            for n, artifact in enumerate(result.artifacts):
                key = self.derivative_key(instance, artifact)
                path = Path(tmp) / f"derivative-{n}.webp"
                await asyncio.to_thread(path.write_bytes, artifact.data)
                try:
                    await self._storage.put_object(
                        key, path, content_type=artifact.mime_type, sha256=artifact.sha256
                    )
                except ObjectAlreadyExists:
                    # same deterministic key, different bytes: the renderer changed
                    # without a RENDERER_VERSION bump. Never overwrite.
                    logger.error(
                        "imaging.processing.derivative_key_conflict",
                        extra={"event": "imaging.processing.derivative_key_conflict", **log},
                    )
                    result = PipelineResult(
                        ProcessingStatus.FAILED, result.classification, "DERIVATIVE_KEY_CONFLICT"
                    )
                    keys.clear()
                    break
                except StorageError:
                    return ProcessingOutcome(
                        ProcessingStatus.PROCESSING, True, "STORAGE_UNAVAILABLE"
                    )
                keys[n] = key

        try:
            outcome = await self._finish(instance, result, keys, correlation_id)
        except Exception as exc:
            logger.warning(
                "imaging.processing.db_error",
                extra={
                    "event": "imaging.processing.db_error",
                    "error_type": type(exc).__name__,
                    **log,
                },
            )
            return ProcessingOutcome(ProcessingStatus.PROCESSING, True, "DATABASE_UNAVAILABLE")
        logger.info(
            "imaging.processing.finished",
            extra={
                "event": "imaging.processing.finished",
                "status": outcome.status.value,
                "error_code": outcome.error_code,
                "classification": result.classification.kind.value
                if result.classification
                else None,
                "derivatives_created": outcome.derivatives_created,
                **log,
            },
        )
        return outcome

    # ------------------------------------------------------------ transactions

    async def _start(
        self,
        organization_id: uuid.UUID,
        instance_id: uuid.UUID,
        first_attempt: bool,
        correlation_id: str | None,
    ) -> ImagingInstance | None:
        async with self._sessions() as session:
            await bind_db_context(session, organization_id=organization_id)
            instance = (
                await session.scalars(
                    select(ImagingInstance).where(
                        ImagingInstance.id == instance_id,
                        ImagingInstance.organization_id == organization_id,
                    )
                )
            ).one_or_none()
            if instance is None:
                await session.rollback()
                return None
            # `instance` stays the snapshot BEFORE this attempt (bulk updates below do not
            # synchronize it): events are emitted only for real state changes.
            already_done = (
                instance.processing_pipeline_version == self.pipeline.version
                and instance.processing_status in {s.value for s in TERMINAL_EVENTS}
            )
            if not already_done:
                await session.execute(
                    update(ImagingInstance)
                    .execution_options(synchronize_session=False)
                    .where(
                        ImagingInstance.id == instance.id,
                        ImagingInstance.organization_id == organization_id,
                    )
                    .values(
                        processing_status=ProcessingStatus.PROCESSING.value,
                        updated_at=datetime.now(UTC),
                    )
                )
                if first_attempt and instance.processing_status is None:
                    await DatabaseEventPublisher(session).publish(
                        _event(
                            instance,
                            "imaging.processing.started",
                            correlation_id,
                            pipeline_version=self.pipeline.version,
                        )
                    )
            await session.commit()
            return instance

    async def _finish(
        self,
        instance: ImagingInstance,
        result: PipelineResult,
        keys: dict[int, str],
        correlation_id: str | None,
    ) -> ProcessingOutcome:
        created: list[uuid.UUID] = []
        async with self._sessions() as session:
            await bind_db_context(session, organization_id=instance.organization_id)
            events = DatabaseEventPublisher(session)
            for n, key in keys.items():
                artifact = result.artifacts[n]
                row = (
                    await session.execute(
                        pg_insert(ImagingDerivative)
                        .values(
                            id=uuid.uuid4(),
                            organization_id=instance.organization_id,
                            instance_id=instance.id,
                            study_id=instance.study_id,
                            series_id=instance.series_id,
                            derivative_type=artifact.derivative_type.value,
                            mime_type=artifact.mime_type,
                            storage_key=key,
                            storage_provider=self._storage.name,
                            storage_bucket=self._storage.bucket,
                            width=artifact.width,
                            height=artifact.height,
                            frame_index=artifact.frame_index,
                            size_bytes=len(artifact.data),
                            source_sha256=instance.sha256,
                            derivative_sha256=artifact.sha256,
                            pipeline_name=self.pipeline.name,
                            pipeline_version=self.pipeline.version,
                            renderer_version=self.pipeline.renderer_version,
                            rendering_params=artifact.params,
                            status="READY",
                        )
                        .on_conflict_do_nothing()
                        .returning(ImagingDerivative.id)
                    )
                ).first()
                if row is not None:
                    created.append(row[0])
                    await events.publish(
                        _event(
                            instance,
                            "imaging.derivative.created",
                            correlation_id,
                            derivative_id=str(row[0]),
                            derivative_type=artifact.derivative_type.value,
                            derivative_sha256=artifact.sha256,
                            source_sha256=instance.sha256,
                            pipeline_version=self.pipeline.version,
                            renderer_version=self.pipeline.renderer_version,
                            frame_index=artifact.frame_index,
                        )
                    )
            changed = (
                instance.processing_status != result.status.value
                or instance.processing_pipeline_version != self.pipeline.version
                or instance.processing_error_code != result.error_code
            )
            if changed:
                await session.execute(
                    update(ImagingInstance)
                    .execution_options(synchronize_session=False)
                    .where(
                        ImagingInstance.id == instance.id,
                        ImagingInstance.organization_id == instance.organization_id,
                    )
                    .values(
                        processing_status=result.status.value,
                        processing_classification=result.classification.kind.value
                        if result.classification
                        else None,
                        processing_error_code=result.error_code,
                        processing_pipeline_version=self.pipeline.version,
                        processed_at=datetime.now(UTC),
                        processing_metadata=result.processing_metadata(),
                        updated_at=datetime.now(UTC),
                    )
                )
                terminal = TERMINAL_EVENTS.get(result.status)
                if terminal:
                    await events.publish(
                        _event(
                            instance,
                            terminal,
                            correlation_id,
                            status=result.status.value,
                            error_code=result.error_code,
                            warnings=result.warnings,
                            classification=result.classification.kind.value
                            if result.classification
                            else None,
                            pipeline_version=self.pipeline.version,
                        )
                    )
            else:
                # same outcome as before: make sure the row does not stay PROCESSING
                await session.execute(
                    update(ImagingInstance)
                    .execution_options(synchronize_session=False)
                    .where(
                        ImagingInstance.id == instance.id,
                        ImagingInstance.organization_id == instance.organization_id,
                    )
                    .values(processing_status=result.status.value)
                )
            await session.commit()
        return ProcessingOutcome(
            result.status, False, result.error_code, len(created), tuple(created)
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _event(
    instance: ImagingInstance, event_type: str, correlation_id: str | None, **payload: object
) -> DomainEvent:
    return DomainEvent(
        event_type=event_type,
        organization_id=str(instance.organization_id),
        aggregate_type="imaging_instance",
        aggregate_id=str(instance.id),
        correlation_id=correlation_id,
        payload={
            "study_id": str(instance.study_id),
            "series_id": str(instance.series_id),
            **payload,
        },
    )
