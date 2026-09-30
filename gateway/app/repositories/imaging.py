"""Imaging Core persistence. Every query is scoped by `organization_id`.

Idempotency is arbitrated by PostgreSQL (unique indexes of migration 0005):
`INSERT ... ON CONFLICT DO NOTHING RETURNING` — a concurrent loser waits for the
winner's commit, gets no row, then reads the winner's row. Never SELECT-then-INSERT.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ImagingInstance, ImagingSeries, ImagingStudy

STORAGE_PENDING = "pending"
STORAGE_STORED = "stored"


class ImagingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------ writes

    async def insert_study_if_absent(self, values: dict[str, Any]) -> ImagingStudy | None:
        stmt = pg_insert(ImagingStudy).values(**values).on_conflict_do_nothing()
        return (await self._session.scalars(stmt.returning(ImagingStudy))).one_or_none()

    async def insert_series_if_absent(self, values: dict[str, Any]) -> ImagingSeries | None:
        stmt = pg_insert(ImagingSeries).values(**values).on_conflict_do_nothing()
        return (await self._session.scalars(stmt.returning(ImagingSeries))).one_or_none()

    async def insert_instance_if_absent(self, values: dict[str, Any]) -> ImagingInstance | None:
        stmt = pg_insert(ImagingInstance).values(**values).on_conflict_do_nothing()
        return (await self._session.scalars(stmt.returning(ImagingInstance))).one_or_none()

    async def mark_instance_stored(
        self, organization_id: uuid.UUID, instance_id: uuid.UUID, now: datetime
    ) -> bool:
        """pending → stored, exactly once: concurrent finalizers race on the
        row; only the one that sees `pending` gets a row back."""
        stmt = (
            update(ImagingInstance)
            .where(
                ImagingInstance.id == instance_id,
                ImagingInstance.organization_id == organization_id,
                ImagingInstance.storage_status == STORAGE_PENDING,
            )
            .values(storage_status=STORAGE_STORED, stored_at=now, updated_at=now)
            .returning(ImagingInstance.id)
        )
        return (await self._session.execute(stmt)).first() is not None

    async def increment_series_instance_count(
        self, organization_id: uuid.UUID, series_id: uuid.UUID, now: datetime
    ) -> None:
        await self._session.execute(
            update(ImagingSeries)
            .where(ImagingSeries.id == series_id, ImagingSeries.organization_id == organization_id)
            .values(instance_count=ImagingSeries.instance_count + 1, updated_at=now)
        )

    # ------------------------------------------------------------ reads

    async def get_study_by_uid(
        self, organization_id: uuid.UUID, study_instance_uid: str
    ) -> ImagingStudy | None:
        stmt = select(ImagingStudy).where(
            ImagingStudy.organization_id == organization_id,
            ImagingStudy.study_instance_uid == study_instance_uid,
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def get_series_by_uid(
        self, organization_id: uuid.UUID, series_instance_uid: str
    ) -> ImagingSeries | None:
        stmt = select(ImagingSeries).where(
            ImagingSeries.organization_id == organization_id,
            ImagingSeries.series_instance_uid == series_instance_uid,
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def get_instance_by_sop(
        self, organization_id: uuid.UUID, sop_instance_uid: str
    ) -> ImagingInstance | None:
        stmt = select(ImagingInstance).where(
            ImagingInstance.organization_id == organization_id,
            ImagingInstance.sop_instance_uid == sop_instance_uid,
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def get_study(
        self, organization_id: uuid.UUID, study_id: uuid.UUID
    ) -> ImagingStudy | None:
        stmt = select(ImagingStudy).where(
            ImagingStudy.id == study_id, ImagingStudy.organization_id == organization_id
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def list_series(
        self, organization_id: uuid.UUID, study_id: uuid.UUID
    ) -> list[ImagingSeries]:
        stmt = (
            select(ImagingSeries)
            .where(
                ImagingSeries.organization_id == organization_id,
                ImagingSeries.study_id == study_id,
            )
            .order_by(ImagingSeries.series_number.nulls_last(), ImagingSeries.created_at)
        )
        return list((await self._session.scalars(stmt)).all())

    async def list_instances(
        self, organization_id: uuid.UUID, study_id: uuid.UUID
    ) -> list[ImagingInstance]:
        stmt = (
            select(ImagingInstance)
            .where(
                ImagingInstance.organization_id == organization_id,
                ImagingInstance.study_id == study_id,
            )
            .order_by(ImagingInstance.instance_number.nulls_last(), ImagingInstance.created_at)
        )
        return list((await self._session.scalars(stmt)).all())

    async def list_pending_instances(
        self, organization_id: uuid.UUID, created_before: datetime, limit: int
    ) -> list[ImagingInstance]:
        """Intents older than the grace period (index ix_imaging_instances_pending)."""
        stmt = (
            select(ImagingInstance)
            .where(
                ImagingInstance.organization_id == organization_id,
                ImagingInstance.storage_status == STORAGE_PENDING,
                ImagingInstance.created_at < created_before,
            )
            .order_by(ImagingInstance.created_at)
            .limit(limit)
        )
        return list((await self._session.scalars(stmt)).all())
