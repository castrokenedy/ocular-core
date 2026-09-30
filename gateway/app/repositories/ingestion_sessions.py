from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IngestionSession


class IngestionSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert_if_absent(self, values: dict[str, Any]) -> IngestionSession | None:
        """Atomic idempotent insert.

        `INSERT ... ON CONFLICT DO NOTHING RETURNING *` lets PostgreSQL arbitrate
        concurrent requests on `ingestion_sessions_idem_uniq`: exactly one wins,
        the others get no row (after waiting for the winner to commit) and then
        read the winner's session. No SELECT-then-INSERT race.

        No conflict target is named on purpose: it keeps working whether the
        existing database enforces uniqueness through a constraint or an index.
        """
        stmt = (
            pg_insert(IngestionSession)
            .values(**values)
            .on_conflict_do_nothing()
            .returning(IngestionSession)
        )
        result = await self._session.scalars(stmt)
        return result.one_or_none()

    async def get_by_idempotency_key(
        self, organization_id: uuid.UUID, idempotency_key: str
    ) -> IngestionSession | None:
        stmt = select(IngestionSession).where(
            IngestionSession.organization_id == organization_id,
            IngestionSession.idempotency_key == idempotency_key,
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def get_for_organization(
        self, organization_id: uuid.UUID, session_id: uuid.UUID, *, for_update: bool = False
    ) -> IngestionSession | None:
        """Tenant-scoped lookup: another organization's session is indistinguishable
        from a missing one."""
        stmt = select(IngestionSession).where(
            IngestionSession.id == session_id,
            IngestionSession.organization_id == organization_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.scalars(stmt)).one_or_none()
