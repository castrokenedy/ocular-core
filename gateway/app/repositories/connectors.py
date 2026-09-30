from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CursorResult, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.connectors.status import (
    DISABLED_CONNECTOR_STATUSES,
    REVOKED_CONNECTOR_STATUSES,
    CredentialStatus,
)
from app.models import Connector, ConnectorCredential


class ConnectorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------ authentication

    async def find_credential(self, token_hash: str) -> ConnectorCredential | None:
        """Lookup by token_hash (unique index). The plaintext is never compared."""
        stmt = select(ConnectorCredential).where(ConnectorCredential.token_hash == token_hash)
        return (await self._session.scalars(stmt)).one_or_none()

    async def find_connector(
        self, organization_id: uuid.UUID, connector_id: uuid.UUID, *, for_update: bool = False
    ) -> Connector | None:
        stmt = select(Connector).where(
            Connector.id == connector_id, Connector.organization_id == organization_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.scalars(stmt)).one_or_none()

    async def touch_credential(self, credential_id: uuid.UUID, now: datetime) -> None:
        await self._session.execute(
            update(ConnectorCredential)
            .where(ConnectorCredential.id == credential_id)
            .values(last_used_at=now)
        )

    # ------------------------------------------------------------ heartbeat

    async def apply_heartbeat(
        self,
        *,
        organization_id: uuid.UUID,
        connector_id: uuid.UUID,
        now: datetime,
        fields: dict[str, Any],
    ) -> tuple[datetime | None, str | None] | None:
        """Updates liveness/metrics. Returns the previous (last_seen_at, version), or
        None if the connector vanished or was revoked/disabled meanwhile."""
        blocked = sorted(REVOKED_CONNECTOR_STATUSES | DISABLED_CONNECTOR_STATUSES)
        connector = await self.find_connector(organization_id, connector_id, for_update=True)
        if connector is None or connector.status in blocked:
            return None
        previous = (connector.last_seen_at, connector.version)
        stmt = (
            update(Connector)
            .where(Connector.id == connector_id, Connector.organization_id == organization_id)
            .values(last_seen_at=now, updated_at=now, status="online", **fields)
        )
        await self._session.execute(stmt)
        return previous

    # ------------------------------------------------------------ admin

    async def list_connectors(self, organization_id: uuid.UUID) -> list[Connector]:
        stmt = (
            select(Connector)
            .where(Connector.organization_id == organization_id)
            .order_by(Connector.created_at, Connector.id)
        )
        return list(await self._session.scalars(stmt))

    async def add_connector(self, connector: Connector) -> Connector:
        self._session.add(connector)
        await self._session.flush()
        await self._session.refresh(connector)
        return connector

    async def list_credentials(
        self, organization_id: uuid.UUID, connector_id: uuid.UUID
    ) -> list[ConnectorCredential]:
        stmt = (
            select(ConnectorCredential)
            .where(
                ConnectorCredential.organization_id == organization_id,
                ConnectorCredential.connector_id == connector_id,
            )
            .order_by(ConnectorCredential.created_at, ConnectorCredential.id)
        )
        return list(await self._session.scalars(stmt))

    async def find_credential_for_org(
        self, organization_id: uuid.UUID, credential_id: uuid.UUID
    ) -> ConnectorCredential | None:
        stmt = (
            select(ConnectorCredential)
            .where(
                ConnectorCredential.id == credential_id,
                ConnectorCredential.organization_id == organization_id,
            )
            .with_for_update()
        )
        return (await self._session.scalars(stmt)).one_or_none()

    async def add_credential(self, credential: ConnectorCredential) -> ConnectorCredential:
        self._session.add(credential)
        await self._session.flush()
        await self._session.refresh(credential)
        return credential

    async def revoke_active_credentials(
        self, organization_id: uuid.UUID, connector_id: uuid.UUID, now: datetime
    ) -> int:
        stmt = (
            update(ConnectorCredential)
            .where(
                ConnectorCredential.organization_id == organization_id,
                ConnectorCredential.connector_id == connector_id,
                ConnectorCredential.status == CredentialStatus.ACTIVE.value,
                ConnectorCredential.revoked_at.is_(None),
            )
            .values(status=CredentialStatus.REVOKED.value, revoked_at=now)
        )
        result: CursorResult[Any] = await self._session.execute(stmt)  # type: ignore[assignment]
        return int(result.rowcount)
