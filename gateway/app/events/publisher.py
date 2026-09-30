"""Domain event publishing abstraction.

The domain depends only on `EventPublisher`. v0.1 ships `DatabaseEventPublisher`,
which appends to `event_log` *inside the caller's transaction* — the state change
and its event commit (or roll back) together. That table doubles as a
transactional outbox: a future relay can forward rows to EventBridge
(`EventBridgeEventPublisher`) without touching the domain.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class DomainEvent:
    event_type: str
    organization_id: str
    aggregate_type: str | None = None
    aggregate_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    correlation_id: str | None = None
    causation_id: str | None = None
    event_version: int = 1
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class EventPublisher(Protocol):
    async def publish(self, event: DomainEvent) -> None: ...


class InMemoryEventPublisher:
    """Test double / local tooling."""

    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.events.append(event)
