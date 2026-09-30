from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.context import current_correlation_id, current_request_id
from app.core.logging import get_logger
from app.domain.connectors.status import ConnectorContext, effective_status
from app.domain.errors import ConnectorDisabled
from app.events.publisher import DomainEvent, EventPublisher
from app.repositories.connectors import ConnectorRepository
from app.schemas.connectors import HeartbeatRequest, HeartbeatResponse
from app.services.tenant import ensure_same_tenant

logger = get_logger(__name__)


async def record_heartbeat(
    session: AsyncSession,
    events: EventPublisher,
    ctx: ConnectorContext,
    request: HeartbeatRequest,
    settings: Settings,
) -> HeartbeatResponse:
    ensure_same_tenant(request.organizationId, ctx)

    fields: dict[str, Any] = {}
    if request.version is not None:
        fields["version"] = request.version
    if request.queueDepth is not None:
        fields["queue_depth"] = request.queueDepth
    if request.diskUsagePercent is not None:
        fields["disk_usage"] = request.diskUsagePercent
    if request.devicesDetected is not None:
        fields["devices_detected"] = request.devicesDetected

    now = datetime.now(UTC)
    previous = await ConnectorRepository(session).apply_heartbeat(
        organization_id=uuid.UUID(ctx.organization_id),
        connector_id=uuid.UUID(ctx.connector_id),
        now=now,
        fields=fields,
    )
    if previous is None:
        raise ConnectorDisabled()
    previous_seen, previous_version = previous

    # Event policy (docs/ARCHITECTURE.md §7): a heartbeat is operational
    # telemetry — it updates the connector snapshot and the logs, NOT event_log.
    # Only meaningful changes become (bounded) domain events.
    for event in _significant_changes(ctx, previous_seen, previous_version, fields, now, settings):
        await events.publish(event)
    await session.commit()

    status = effective_status(
        stored_status="online",
        last_seen_at=now,
        now=now,
        online_window_seconds=settings.connector_online_window_seconds,
        offline_after_seconds=settings.connector_offline_after_seconds,
    )
    logger.info(
        "connector.heartbeat",
        extra={
            "event": "connector.heartbeat",
            "queue_depth": fields.get("queue_depth"),
            "disk_usage": fields.get("disk_usage"),
            "devices_detected": fields.get("devices_detected"),
            "reported_status": request.status,
        },
    )
    return HeartbeatResponse(
        accepted=True, serverTime=now, connectorId=ctx.connector_id, status=status.value
    )


def _significant_changes(
    ctx: ConnectorContext,
    previous_seen: datetime | None,
    previous_version: str | None,
    fields: dict[str, Any],
    now: datetime,
    settings: Settings,
) -> list[DomainEvent]:
    def event(event_type: str, **payload: Any) -> DomainEvent:
        return DomainEvent(
            event_type=event_type,
            organization_id=ctx.organization_id,
            aggregate_type="connector",
            aggregate_id=ctx.connector_id,
            correlation_id=current_correlation_id(),
            causation_id=current_request_id(),
            payload=payload,
        )

    changes: list[DomainEvent] = []
    gap = None if previous_seen is None else (now - previous_seen).total_seconds()
    if gap is None or gap > settings.connector_reconnect_event_after_seconds:
        changes.append(
            event(
                "connector.online",
                first_contact=previous_seen is None,
                offline_seconds=None if gap is None else int(gap),
            )
        )
    new_version = fields.get("version")
    if new_version is not None and previous_version is not None and new_version != previous_version:
        changes.append(
            event("connector.version_changed", previous=previous_version, current=new_version)
        )
    return changes
