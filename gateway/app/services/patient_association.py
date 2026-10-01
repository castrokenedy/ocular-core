"""Patient association: candidate retrieval for matching + the explicit manual link.

Two capabilities, both scoped to one organization:

* `database_patient_candidates` — the CandidateProvider used by DicomIngestionService
  when PATIENT_MATCHING_ENABLED=true (opt-in; default off = every study UNMATCHED).
  Exact, indexed lookup of the DICOM PatientID as patients.medical_record_number.
  The decision itself stays in app.domain.patients.matching.decide_match (unique
  identifier → MATCHED, several → CONFLICT, none → UNMATCHED).
* `StudyPatientLinkService.link_study_to_patient` — the single authority for a human
  linking an unlinked study to a patient. The CLI uses it today; a future Admin API
  and Patient Reconciliation Queue must reuse it, never write imaging_studies directly.

Linking is a database association only: the study is not copied, no object is moved,
nothing is reprocessed, derivatives stay as they are.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.context import current_correlation_id, current_request_id
from app.core.db_context import bind_db_context
from app.core.logging import get_logger
from app.domain.errors import InvalidRequest, NotFound, PatientLinkConflict
from app.domain.patients.matching import PatientCandidate, PatientMatchingInput
from app.events.database import DatabaseEventPublisher
from app.events.publisher import DomainEvent, EventPublisher
from app.models import ImagingStudy
from app.repositories.audit import AuditLogRepository
from app.repositories.patients import PatientRepository
from app.services.dicom_ingestion import CandidateProvider, no_patient_candidates

logger = get_logger(__name__)

PATIENT_LINKED_EVENT = "imaging.study.patient_linked"
MATCH_RESULT_MANUAL = "MANUAL"  # visible in match_result: the association was a human decision
MAX_REASON_LENGTH = 500


def database_patient_candidates(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> CandidateProvider:
    async def provide(
        organization_id: uuid.UUID, subject: PatientMatchingInput
    ) -> list[PatientCandidate]:
        if subject.external_id is None:
            return []
        async with sessionmaker() as session:
            await bind_db_context(session, organization_id=organization_id)
            return await PatientRepository(session).find_by_medical_record_number(
                organization_id, subject.external_id
            )

    return provide


def candidate_provider(
    settings: Settings, sessionmaker: async_sessionmaker[AsyncSession]
) -> CandidateProvider:
    return (
        database_patient_candidates(sessionmaker)
        if settings.patient_matching_enabled
        else no_patient_candidates
    )


@dataclass(frozen=True, slots=True)
class LinkActor:
    """Who decided the link. `user` = Admin API user (sub); `cli` = local operator."""

    kind: Literal["user", "cli"]
    id: str

    @property
    def user_id(self) -> uuid.UUID | None:
        return uuid.UUID(self.id) if self.kind == "user" else None


@dataclass(frozen=True, slots=True)
class StudyPatientLink:
    status: Literal["linked", "already_linked"]
    organization_id: uuid.UUID
    study_id: uuid.UUID
    patient_id: uuid.UUID
    match_result: str | None
    previous_match_result: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "organization_id": str(self.organization_id),
            "study_id": str(self.study_id),
            "patient_id": str(self.patient_id),
            "match_result": self.match_result,
            "previous_match_result": self.previous_match_result,
        }


class StudyPatientLinkService:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        *,
        publisher_factory: Callable[[AsyncSession], EventPublisher] = DatabaseEventPublisher,
    ) -> None:
        self._sessions = sessionmaker
        self._publisher_factory = publisher_factory

    async def link_study_to_patient(
        self,
        *,
        organization_id: uuid.UUID,
        study_id: uuid.UUID,
        patient_id: uuid.UUID,
        actor: LinkActor,
        reason: str,
    ) -> StudyPatientLink:
        """Link an UNLINKED study to a patient of the same organization.

        * same link again → `already_linked`, no new event or audit entry (idempotent);
        * study linked to another patient → PatientLinkConflict (no silent reassignment);
        * study or patient missing, or in another organization → NotFound (indistinct).
        """
        reason = " ".join(reason.split())
        if not reason or len(reason) > MAX_REASON_LENGTH:
            raise InvalidRequest(f"A reason (1..{MAX_REASON_LENGTH} characters) is required.")
        if not actor.id.strip():
            raise InvalidRequest("An actor is required.")

        async with self._sessions() as session, session.begin():
            await bind_db_context(session, organization_id=organization_id)
            study = (
                await session.execute(
                    select(ImagingStudy.patient_id, ImagingStudy.status, ImagingStudy.match_result)
                    .where(
                        ImagingStudy.id == study_id,
                        ImagingStudy.organization_id == organization_id,
                    )
                    .with_for_update()
                )
            ).one_or_none()
            if study is None:
                raise NotFound("Study not found.")
            if not await PatientRepository(session).exists(organization_id, patient_id):
                raise NotFound("Patient not found.")
            if study.patient_id == patient_id:
                return StudyPatientLink(
                    "already_linked",
                    organization_id,
                    study_id,
                    patient_id,
                    study.match_result,
                    study.match_result,
                )
            if study.patient_id is not None:
                raise PatientLinkConflict()

            now = datetime.now(UTC)
            await session.execute(
                update(ImagingStudy)
                .where(
                    ImagingStudy.id == study_id,
                    ImagingStudy.organization_id == organization_id,
                    ImagingStudy.patient_id.is_(None),
                )
                .values(
                    patient_id=patient_id,
                    match_result=MATCH_RESULT_MANUAL,
                    status="matched" if study.status == "unmatched" else study.status,
                    updated_at=now,
                )
                .execution_options(synchronize_session=False)
            )
            details = {
                "study_id": str(study_id),
                "patient_id": str(patient_id),
                "actor_type": actor.kind,
                "actor_id": actor.id,
                "reason": reason,
                "previous_match_result": study.match_result,
                "previous_status": study.status,
            }
            await self._publisher_factory(session).publish(
                DomainEvent(
                    event_type=PATIENT_LINKED_EVENT,
                    organization_id=str(organization_id),
                    aggregate_type="imaging_study",
                    aggregate_id=str(study_id),
                    payload=details,
                    correlation_id=current_correlation_id() or None,
                    causation_id=current_request_id() or None,
                    occurred_at=now,
                )
            )
            AuditLogRepository(session).record(
                organization_id=organization_id,
                action=PATIENT_LINKED_EVENT,
                entity_type="imaging_study",
                entity_id=study_id,
                metadata={**details, "correlation_id": current_correlation_id() or None},
                user_id=actor.user_id,
            )

        logger.info(
            PATIENT_LINKED_EVENT,
            extra={
                "event": PATIENT_LINKED_EVENT,
                "organization_id": str(organization_id),
                "study_id": str(study_id),
                "patient_id": str(patient_id),
                "actor_type": actor.kind,
            },
        )
        return StudyPatientLink(
            "linked",
            organization_id,
            study_id,
            patient_id,
            MATCH_RESULT_MANUAL,
            study.match_result,
        )
