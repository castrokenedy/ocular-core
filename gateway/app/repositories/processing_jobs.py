from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.processing.jobs import JobType
from app.models import ProcessingJob

INGESTION_SESSION_ENTITY = "ingestion_session"


class ProcessingJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, job: ProcessingJob) -> ProcessingJob:
        self._session.add(job)
        await self._session.flush()
        return job

    async def find_completion_job(
        self, organization_id: uuid.UUID, session_id: uuid.UUID
    ) -> ProcessingJob | None:
        """The `dicom_validation` job enqueued by `complete` for this session (the
        oldest one, if a legacy writer created several). Index: migration 0003."""
        stmt = (
            select(ProcessingJob)
            .where(
                ProcessingJob.organization_id == organization_id,
                ProcessingJob.entity_type == INGESTION_SESSION_ENTITY,
                ProcessingJob.entity_id == session_id,
                ProcessingJob.type == JobType.DICOM_VALIDATION.value,
            )
            .order_by(ProcessingJob.created_at, ProcessingJob.id)
            .limit(1)
        )
        return (await self._session.scalars(stmt)).one_or_none()
