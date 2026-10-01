"""DicomIngestionService — persist one DICOM original: storage + Imaging Core.

    read-only inspection (SHA-256 over the exact bytes, parse, validate)
    → patient matching input (conservative; no automatic patient creation)
    → TX A  resolve/create Study, Series (ON CONFLICT) and record the Instance
            INTENT: storage_status='pending', sha256, a freshly allocated key
    → upload the original to that key (write-once, server-verified SHA-256)
    → TX B  pending → stored (exactly once), series count, events, job, audit

Consistency (docs/STORAGE_CONSISTENCY.md): the database row always exists
BEFORE the object, and it only says "stored" after the object was verified.
  * storage fails       → row stays `pending` (never reported as stored); a
                          retry of the same file resumes it; reconciliation
                          reports it. Nothing is deleted.
  * TX B fails          → object exists, row `pending`; a retry or
                          `reconcile_pending()` completes it (object verified).
  * crash anywhere      → same two cases. An orphan object (object without a
                          row) cannot be produced by this pipeline.
The pipeline never deletes objects.

Idempotency (per organization, enforced by unique indexes):
  * same SOPInstanceUID + same SHA-256, stored → replay: no new rows, events or jobs;
  * same SOPInstanceUID + same SHA-256, pending → resume the earlier intent;
  * same SOPInstanceUID + different SHA-256 (or a legacy row without checksum)
    → DICOM_INSTANCE_CONFLICT; the stored original is never touched.

Logs and events carry only technical ids, UIDs, modality and SHA-256 — no PHI.
The same service backs the CLI (`ingest-dicom`) and any future HTTP/worker entry point.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.context import (
    correlation_id_var,
    current_correlation_id,
    current_request_id,
    new_id,
    organization_id_var,
)
from app.core.db_context import bind_db_context
from app.core.logging import get_logger
from app.dicom import DicomInspection, ValidationStatus, inspect_file
from app.domain.errors import (
    DicomInstanceConflict,
    DicomInvalid,
    DicomSeriesConflict,
    StorageIntegrityError,
    StorageUnavailableError,
)
from app.domain.imaging.records import (
    ImagingGraph,
    build_imaging_graph,
    to_imaging_instance_row,
    to_imaging_series_row,
    to_imaging_study_row,
)
from app.domain.patients.matching import (
    MatchDecision,
    MatchOutcome,
    PatientCandidate,
    PatientMatchingInput,
    decide_match,
)
from app.domain.processing.jobs import JobPriority, JobStatus, JobType
from app.events.database import DatabaseEventPublisher
from app.events.publisher import DomainEvent, EventPublisher
from app.imaging.vocabulary import PIPELINE_VERSION
from app.models import ImagingInstance, ImagingSeries, ImagingStudy, ProcessingJob
from app.repositories.audit import AuditLogRepository
from app.repositories.imaging import STORAGE_PENDING, STORAGE_STORED, ImagingRepository
from app.storage import (
    ChecksumMismatch,
    ObjectAlreadyExists,
    ObjectStorageProvider,
    StorageError,
    imaging_original_key,
)

logger = get_logger(__name__)

DICOM_CONTENT_TYPE = "application/dicom"
IMAGING_INSTANCE_ENTITY = "imaging_instance"

# Imaging Core vocabulary (src/types/imaging.ts: ImagingStatus).
STUDY_STATUS_UNMATCHED = "unmatched"
STUDY_STATUS_MATCHED = "matched"

# Looks up patients that share the DICOM PatientID (same issuer). The default
# returns none: without a trusted candidate the study stays UNMATCHED.
CandidateProvider = Callable[[uuid.UUID, PatientMatchingInput], Awaitable[list[PatientCandidate]]]


async def no_patient_candidates(
    _organization_id: uuid.UUID, _subject: PatientMatchingInput
) -> list[PatientCandidate]:
    return []


@dataclass(frozen=True, slots=True)
class IngestionOutcome:
    """PHI-free summary of one ingestion (CLI output, logs, API responses)."""

    status: str  # "stored" | "duplicate"
    duplicated: bool
    organization_id: uuid.UUID
    study_id: uuid.UUID
    series_id: uuid.UUID
    instance_id: uuid.UUID
    study_instance_uid: str
    series_instance_uid: str
    sop_instance_uid: str
    sha256: str
    size_bytes: int
    storage_provider: str
    storage_bucket: str | None
    storage_key: str
    study_created: bool
    series_created: bool
    study_status: str
    match_outcome: str
    validation_status: str
    warnings: tuple[str, ...]
    processing_job_id: uuid.UUID | None
    correlation_id: str
    object_restored: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "duplicated": self.duplicated,
            "organization_id": str(self.organization_id),
            "study_id": str(self.study_id),
            "series_id": str(self.series_id),
            "instance_id": str(self.instance_id),
            "study_instance_uid": self.study_instance_uid,
            "series_instance_uid": self.series_instance_uid,
            "sop_instance_uid": self.sop_instance_uid,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "storage_provider": self.storage_provider,
            "storage_bucket": self.storage_bucket,
            "storage_key": self.storage_key,
            "study_created": self.study_created,
            "series_created": self.series_created,
            "study_status": self.study_status,
            "match_outcome": self.match_outcome,
            "validation_status": self.validation_status,
            "warnings": list(self.warnings),
            "processing_job_id": str(self.processing_job_id) if self.processing_job_id else None,
            "correlation_id": self.correlation_id,
            "object_restored": self.object_restored,
        }

    def log_ids(self) -> dict[str, str]:
        """Technical identifiers allowed in logs (no PHI)."""
        return {
            "study_id": str(self.study_id),
            "series_id": str(self.series_id),
            "instance_id": str(self.instance_id),
            "sop_instance_uid": self.sop_instance_uid,
            "sha256": self.sha256,
            "storage_key": self.storage_key,
        }


@dataclass(frozen=True, slots=True)
class _Intent:
    study: ImagingStudy
    series: ImagingSeries
    instance: ImagingInstance
    study_created: bool
    series_created: bool
    state: str  # "new" | "resume" | "replay"


@dataclass(frozen=True, slots=True)
class _ConflictFacts:
    instance_id: uuid.UUID
    sop_instance_uid: str | None
    existing_sha256: str | None
    incoming_sha256: str
    reason: str  # sha256_differs | legacy_row_without_checksum


@dataclass(frozen=True, slots=True)
class ReconciliationReport:
    examined: int
    completed: list[uuid.UUID]
    missing_object: list[uuid.UUID]
    checksum_mismatch: list[uuid.UUID]

    def to_dict(self) -> dict[str, Any]:
        return {
            "examined": self.examined,
            "completed": [str(i) for i in self.completed],
            "missing_object": [str(i) for i in self.missing_object],
            "checksum_mismatch": [str(i) for i in self.checksum_mismatch],
        }


@contextmanager
def _log_context(organization_id: uuid.UUID) -> Iterator[str]:
    """Organization + correlation id for logs/events; keeps an incoming request's ids."""
    correlation = current_correlation_id() or new_id()
    org_token = organization_id_var.set(str(organization_id))
    corr_token = correlation_id_var.set(correlation)
    try:
        yield correlation
    finally:
        organization_id_var.reset(org_token)
        correlation_id_var.reset(corr_token)


class DicomIngestionService:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        storage: ObjectStorageProvider,
        *,
        verify_readback: bool = False,
        processing_job_max_attempts: int = 5,
        candidate_provider: CandidateProvider = no_patient_candidates,
        publisher_factory: Callable[[AsyncSession], EventPublisher] = DatabaseEventPublisher,
    ) -> None:
        self._sessions = sessionmaker
        self._storage = storage
        self._verify_readback = verify_readback
        self._max_attempts = processing_job_max_attempts
        self._candidates = candidate_provider
        self._publisher_factory = publisher_factory

    # ================================================================ ingest

    async def ingest_file(
        self,
        path: Path,
        organization_id: uuid.UUID,
        *,
        connector_id: uuid.UUID | None = None,
        source: str = "dicom",
    ) -> IngestionOutcome:
        with _log_context(organization_id) as correlation_id:
            inspection = inspect_file(path)  # read-only; SHA-256 over the exact bytes
            if inspection.validation.status is ValidationStatus.INVALID or (
                inspection.metadata is None or inspection.sha256 is None
            ):
                codes = [i.code for i in inspection.validation.errors]
                logger.warning(
                    "imaging.ingest.rejected",
                    extra={"event": "imaging.ingest.rejected", "issue_codes": codes},
                )
                raise DicomInvalid(codes)
            assert inspection.size_bytes is not None  # noqa: S101 - set with sha256
            sha256 = inspection.sha256

            graph = build_imaging_graph(
                inspection.metadata,
                inspection.validation,
                organization_id=organization_id,
                storage_key="",  # allocated in TX A from internal ids
                sha256=sha256,
                size_bytes=inspection.size_bytes,
            )
            subject = PatientMatchingInput.from_metadata(inspection.metadata)
            decision = decide_match(subject, await self._candidates(organization_id, subject))
            logger.info(
                "imaging.ingest.received",
                extra={
                    "event": "imaging.ingest.received",
                    "validation_status": inspection.validation.status.value,
                    **inspection.metadata.log_fields(sha256),
                },
            )

            intent = await self._record_intent(
                graph, inspection, decision, organization_id, connector_id, source
            )
            instance = intent.instance
            key = instance.storage_path
            outcome = IngestionOutcome(
                status="duplicate",
                duplicated=True,
                organization_id=organization_id,
                study_id=intent.study.id,
                series_id=intent.series.id,
                instance_id=instance.id,
                study_instance_uid=graph.study.study_instance_uid,
                series_instance_uid=graph.series.series_instance_uid,
                sop_instance_uid=graph.instance.sop_instance_uid,
                sha256=sha256,
                size_bytes=inspection.size_bytes,
                storage_provider=instance.storage_provider or self._storage.name,
                storage_bucket=instance.storage_bucket,
                storage_key=key,
                study_created=intent.study_created,
                series_created=intent.series_created,
                study_status=intent.study.status,
                match_outcome=decision.outcome.value,
                validation_status=inspection.validation.status.value,
                warnings=tuple(i.code for i in inspection.validation.warnings),
                processing_job_id=None,
                correlation_id=correlation_id,
            )
            log_ids = outcome.log_ids()

            if intent.state == "replay":
                restored = await self._ensure_object(key, path, sha256, instance.id)
                logger.info(
                    "imaging.instance.duplicate",
                    extra={"event": "imaging.instance.duplicate", **log_ids},
                )
                return replace(outcome, object_restored=restored)

            await self._upload(key, path, sha256, log_ids)
            job_id = await self._finalize(intent, correlation_id)
            if job_id is None:  # a concurrent ingestion finalized the same intent first
                logger.info(
                    "imaging.instance.duplicate",
                    extra={"event": "imaging.instance.duplicate", **log_ids},
                )
                return outcome
            logger.info(
                "imaging.instance.stored",
                extra={
                    "event": "imaging.instance.stored",
                    "processing_job_id": str(job_id),
                    "resumed": intent.state == "resume",
                    **log_ids,
                },
            )
            return replace(outcome, status="stored", duplicated=False, processing_job_id=job_id)

    # ================================================================ TX A

    async def _record_intent(
        self,
        graph: ImagingGraph,
        inspection: DicomInspection,
        decision: MatchDecision,
        organization_id: uuid.UUID,
        connector_id: uuid.UUID | None,
        source: str,
    ) -> _Intent:
        assert inspection.metadata is not None  # noqa: S101
        now = datetime.now(UTC)
        async with self._sessions() as session:
            await bind_db_context(session, organization_id=organization_id)
            repo = ImagingRepository(session)
            events = self._publisher_factory(session)

            # ---- study
            matched = decision.outcome is MatchOutcome.MATCHED and decision.patient_id is not None
            study_values = {
                **to_imaging_study_row(replace(graph.study, source=source)),
                "id": uuid.uuid4(),
                "patient_id": uuid.UUID(decision.patient_id)
                if matched and decision.patient_id
                else None,
                "status": STUDY_STATUS_MATCHED if matched else STUDY_STATUS_UNMATCHED,
                "match_result": decision.outcome.value,
                "received_at": now,
                "created_at": now,
                "updated_at": now,
                "metadata_": {
                    "ingested_by": "ocular-gateway",
                    "match_reason": decision.reason,
                    "connector_id": str(connector_id) if connector_id else None,
                },
            }
            study = await repo.insert_study_if_absent(study_values)
            study_created = study is not None
            if study is None:
                study = await repo.get_study_by_uid(organization_id, graph.study.study_instance_uid)
            if study is None:  # pragma: no cover - the conflicting row is committed
                raise RuntimeError("Study conflict without a visible row.")

            # ---- series
            equipment = inspection.metadata.equipment
            series_values = {
                **to_imaging_series_row(graph.series, study.id),
                "id": uuid.uuid4(),
                "created_at": now,
                "updated_at": now,
                "metadata_": {
                    "manufacturer": equipment.manufacturer,
                    "manufacturer_model_name": equipment.manufacturer_model_name,
                    "software_versions": equipment.software_versions,
                },
            }
            series = await repo.insert_series_if_absent(series_values)
            series_created = series is not None
            if series is None:
                series = await repo.get_series_by_uid(
                    organization_id, graph.series.series_instance_uid
                )
            if series is None:  # pragma: no cover
                raise RuntimeError("Series conflict without a visible row.")
            if series.study_id != study.id:
                conflicting_series_id = str(series.id)
                await session.rollback()  # discard a study created above, if any
                logger.warning(
                    "imaging.series.conflict",
                    extra={
                        "event": "imaging.series.conflict",
                        "series_id": conflicting_series_id,
                        "series_instance_uid": graph.series.series_instance_uid,
                    },
                )
                raise DicomSeriesConflict()

            # ---- instance intent
            instance_id = uuid.uuid4()
            key = imaging_original_key(organization_id, study.id, series.id, instance_id)
            instance_row = to_imaging_instance_row(
                replace(graph.instance, storage_key=key), study.id, series.id
            )
            instance_row["metadata_"] = {
                **instance_row.pop("metadata"),
                "validation_status": inspection.validation.status.value,
                "warnings": [i.code for i in inspection.validation.warnings],
                "image_laterality": graph.instance.image_laterality,
            }
            instance = await repo.insert_instance_if_absent(
                {
                    **instance_row,
                    "id": instance_id,
                    "sha256": graph.instance.sha256,
                    "size_bytes": graph.instance.size_bytes,
                    "storage_provider": self._storage.name,
                    "storage_bucket": self._storage.bucket,
                    "storage_status": STORAGE_PENDING,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            state = "new"
            if instance is None:
                existing = await repo.get_instance_by_sop(
                    organization_id, graph.instance.sop_instance_uid
                )
                if existing is None:  # pragma: no cover
                    raise RuntimeError("Instance conflict without a visible row.")
                if existing.sha256 is None or existing.sha256 != graph.instance.sha256:
                    conflict = _ConflictFacts(
                        instance_id=existing.id,
                        sop_instance_uid=existing.sop_instance_uid,
                        existing_sha256=existing.sha256,
                        incoming_sha256=graph.instance.sha256,
                        reason="legacy_row_without_checksum"
                        if existing.sha256 is None
                        else "sha256_differs",
                    )
                    await session.rollback()  # discard any study/series created above
                    await self._record_conflict(organization_id, conflict)
                    raise DicomInstanceConflict(
                        instance_id=str(conflict.instance_id), reason=conflict.reason
                    )
                instance = existing
                state = "replay" if existing.storage_status == STORAGE_STORED else "resume"

            if study_created:
                await events.publish(
                    _event(
                        organization_id,
                        "imaging.study.created",
                        "imaging_study",
                        study.id,
                        study_instance_uid=graph.study.study_instance_uid,
                        modality=graph.study.modality,
                        status=study.status,
                        match_result=decision.outcome.value,
                    )
                )
                AuditLogRepository(session).record(
                    organization_id=organization_id,
                    action="imaging.study.received",
                    entity_type="imaging_study",
                    entity_id=study.id,
                    metadata={
                        "source": source,
                        "modality": graph.study.modality,
                        "correlation_id": current_correlation_id(),
                    },
                )
            if series_created:
                await events.publish(
                    _event(
                        organization_id,
                        "imaging.series.created",
                        "imaging_series",
                        series.id,
                        study_id=str(study.id),
                        series_instance_uid=graph.series.series_instance_uid,
                        modality=graph.series.modality,
                    )
                )
            await session.commit()
            return _Intent(study, series, instance, study_created, series_created, state)

    async def _record_conflict(self, organization_id: uuid.UUID, conflict: _ConflictFacts) -> None:
        """The rejected attempt is itself a fact worth keeping (event + audit)."""
        async with self._sessions() as session:
            await bind_db_context(session, organization_id=organization_id)
            await self._publisher_factory(session).publish(
                _event(
                    organization_id,
                    "imaging.instance.conflict",
                    IMAGING_INSTANCE_ENTITY,
                    conflict.instance_id,
                    sop_instance_uid=conflict.sop_instance_uid,
                    existing_sha256=conflict.existing_sha256,
                    incoming_sha256=conflict.incoming_sha256,
                    reason=conflict.reason,
                )
            )
            AuditLogRepository(session).record(
                organization_id=organization_id,
                action="imaging.instance.conflict",
                entity_type=IMAGING_INSTANCE_ENTITY,
                entity_id=conflict.instance_id,
                metadata={
                    "reason": conflict.reason,
                    "incoming_sha256": conflict.incoming_sha256,
                    "correlation_id": current_correlation_id(),
                },
            )
            await session.commit()
        logger.warning(
            "imaging.instance.conflict",
            extra={
                "event": "imaging.instance.conflict",
                "instance_id": str(conflict.instance_id),
                "sop_instance_uid": conflict.sop_instance_uid,
                "existing_sha256": conflict.existing_sha256,
                "incoming_sha256": conflict.incoming_sha256,
                "reason": conflict.reason,
            },
        )

    # ================================================================ storage

    async def _upload(self, key: str, path: Path, sha256: str, log_ids: dict[str, str]) -> None:
        try:
            await self._storage.put_object(
                key, path, content_type=DICOM_CONTENT_TYPE, sha256=sha256
            )
            if self._verify_readback and await self._storage.read_sha256(key) != sha256:
                raise ChecksumMismatch("Read-back SHA-256 differs.")
        except ChecksumMismatch:
            # e.g. the source changed after it was hashed. The intent stays pending.
            logger.error(
                "imaging.storage.integrity_error",
                extra={"event": "imaging.storage.integrity_error", **log_ids},
            )
            raise StorageIntegrityError() from None
        except ObjectAlreadyExists:
            # The key is freshly allocated from a UUID: different bytes there mean
            # something outside this pipeline wrote it. Never overwrite.
            logger.error(
                "imaging.storage.key_collision",
                extra={"event": "imaging.storage.key_collision", **log_ids},
            )
            raise StorageIntegrityError("Storage key already holds different content.") from None
        except StorageError as exc:
            logger.error(
                "imaging.storage.unavailable",
                extra={
                    "event": "imaging.storage.unavailable",
                    "error_type": type(exc).__name__,
                    **log_ids,
                },
            )
            raise StorageUnavailableError() from None

    async def _ensure_object(
        self, key: str, path: Path, sha256: str, instance_id: uuid.UUID
    ) -> bool:
        """Replay of a stored instance: if its object vanished (should never happen),
        restore it from the byte-identical file that was just re-sent."""
        try:
            head = await self._storage.head(key)
        except StorageError:
            return False  # replay answer does not depend on storage availability
        if head is not None:
            return False
        logger.error(
            "imaging.storage.object_missing",
            extra={"event": "imaging.storage.object_missing", "instance_id": str(instance_id)},
        )
        await self._upload(key, path, sha256, {"instance_id": str(instance_id)})
        return True

    # ================================================================ TX B

    async def _finalize(self, intent: _Intent, correlation_id: str) -> uuid.UUID | None:
        """pending → stored + side effects, exactly once. None when another
        ingestion already finalized this intent."""
        instance = intent.instance
        organization_id = instance.organization_id
        sha256 = instance.sha256
        now = datetime.now(UTC)
        async with self._sessions() as session:
            await bind_db_context(session, organization_id=organization_id)
            repo = ImagingRepository(session)
            if not await repo.mark_instance_stored(organization_id, intent.instance.id, now):
                await session.rollback()
                return None
            await repo.increment_series_instance_count(organization_id, intent.series.id, now)
            events = self._publisher_factory(session)
            job = ProcessingJob(
                id=uuid.uuid4(),
                organization_id=organization_id,
                type=JobType.DICOM_VALIDATION.value,
                entity_type=IMAGING_INSTANCE_ENTITY,
                entity_id=intent.instance.id,
                status=JobStatus.QUEUED.value,
                attempts=0,
                max_attempts=self._max_attempts,
                priority=JobPriority.NORMAL,
                correlation_id=correlation_id,
                # consumed by the imaging worker (app/workers); one per pipeline version
                pipeline_version=PIPELINE_VERSION,
                metadata_={
                    "trigger": "imaging.instance.stored",
                    "study_id": str(intent.study.id),
                    "series_id": str(intent.series.id),
                    "sop_instance_uid": instance.sop_instance_uid,
                    "sha256": sha256,
                    "storage_key": instance.storage_path,
                    "correlation_id": correlation_id,
                    "request_id": current_request_id() or None,
                },
            )
            session.add(job)
            await events.publish(
                _event(
                    organization_id,
                    "imaging.instance.stored",
                    IMAGING_INSTANCE_ENTITY,
                    intent.instance.id,
                    study_id=str(intent.study.id),
                    series_id=str(intent.series.id),
                    sop_instance_uid=instance.sop_instance_uid,
                    sha256=sha256,
                    size_bytes=instance.size_bytes,
                    storage_provider=intent.instance.storage_provider,
                    storage_key=intent.instance.storage_path,
                )
            )
            await events.publish(
                _event(
                    organization_id,
                    "processing.job.created",
                    "processing_job",
                    job.id,
                    type=job.type,
                    entity_type=IMAGING_INSTANCE_ENTITY,
                    entity_id=str(intent.instance.id),
                )
            )
            AuditLogRepository(session).record(
                organization_id=organization_id,
                action="imaging.instance.created",
                entity_type=IMAGING_INSTANCE_ENTITY,
                entity_id=intent.instance.id,
                metadata={
                    "series_id": str(intent.series.id),
                    "sha256": sha256,
                    "processing_job_id": str(job.id),
                    "correlation_id": correlation_id,
                },
            )
            await session.commit()
            return job.id

    # ================================================================ reconciliation

    async def reconcile_pending(
        self,
        organization_id: uuid.UUID,
        *,
        older_than: timedelta = timedelta(minutes=15),
        limit: int = 100,
    ) -> ReconciliationReport:
        """Complete intents whose object is present and verified; report the rest.

        Never deletes and never rewrites objects. `missing_object` intents are
        resolved by re-sending the same file (the ingestion resumes them);
        `checksum_mismatch` needs human investigation.
        """
        with _log_context(organization_id) as correlation_id:
            async with self._sessions() as session:
                await bind_db_context(session, organization_id=organization_id)
                pending = await ImagingRepository(session).list_pending_instances(
                    organization_id, datetime.now(UTC) - older_than, limit
                )
                await session.commit()

            completed: list[uuid.UUID] = []
            missing: list[uuid.UUID] = []
            mismatch: list[uuid.UUID] = []
            for row in pending:
                actual = await self._storage.read_sha256(row.storage_path)
                if actual is None:
                    missing.append(row.id)
                    continue
                if actual != row.sha256:
                    mismatch.append(row.id)
                    logger.error(
                        "imaging.reconcile.checksum_mismatch",
                        extra={
                            "event": "imaging.reconcile.checksum_mismatch",
                            "instance_id": str(row.id),
                        },
                    )
                    continue
                intent = await self._load_intent(organization_id, row)
                job_id = await self._finalize(intent, correlation_id)
                if job_id is not None:
                    completed.append(row.id)
            report = ReconciliationReport(len(pending), completed, missing, mismatch)
            logger.info(
                "imaging.reconcile.finished",
                extra={
                    "event": "imaging.reconcile.finished",
                    "examined": report.examined,
                    "completed": len(completed),
                    "missing_object": len(missing),
                    "checksum_mismatch": len(mismatch),
                },
            )
            return report

    async def _load_intent(self, organization_id: uuid.UUID, row: ImagingInstance) -> _Intent:
        async with self._sessions() as session:
            await bind_db_context(session, organization_id=organization_id)
            study = await ImagingRepository(session).get_study(organization_id, row.study_id)
            series = await session.get(ImagingSeries, row.series_id)
            await session.commit()
        if study is None or series is None:  # pragma: no cover - FK guarantees
            raise RuntimeError("Pending instance without study/series.")
        return _Intent(study, series, row, False, False, "resume")


def _event(
    organization_id: uuid.UUID,
    event_type: str,
    aggregate_type: str,
    aggregate_id: uuid.UUID,
    **payload: object,
) -> DomainEvent:
    return DomainEvent(
        event_type=event_type,
        organization_id=str(organization_id),
        aggregate_type=aggregate_type,
        aggregate_id=str(aggregate_id),
        correlation_id=current_correlation_id() or None,
        causation_id=current_request_id() or None,
        payload=dict(payload),
    )
