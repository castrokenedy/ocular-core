from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.events.publisher import DomainEvent
from app.models import EventLog


class DatabaseEventPublisher:
    """Appends events to `event_log` within the current unit of work (no own commit)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def publish(self, event: DomainEvent) -> None:
        self._session.add(
            EventLog(
                organization_id=uuid.UUID(event.organization_id),
                event_id=uuid.UUID(event.event_id),
                event_type=event.event_type,
                event_version=event.event_version,
                aggregate_type=event.aggregate_type,
                aggregate_id=uuid.UUID(event.aggregate_id) if event.aggregate_id else None,
                correlation_id=event.correlation_id,
                causation_id=event.causation_id,
                payload=event.payload,
                occurred_at=event.occurred_at,
            )
        )
