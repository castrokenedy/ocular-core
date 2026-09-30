"""Connector domain rules: effective status and credential acceptance."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from app.domain.connectors.scopes import Scope


class ConnectorStatus(StrEnum):
    REGISTERED = "registered"
    ONLINE = "online"
    DEGRADED = "degraded"
    OFFLINE = "offline"
    REVOKED = "revoked"
    DISABLED = "disabled"


class CredentialStatus(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"


# connectors.status values that block authentication.
REVOKED_CONNECTOR_STATUSES = frozenset({ConnectorStatus.REVOKED.value})
DISABLED_CONNECTOR_STATUSES = frozenset({ConnectorStatus.DISABLED.value})


def effective_status(
    *,
    stored_status: str | None,
    last_seen_at: datetime | None,
    now: datetime,
    online_window_seconds: int,
    offline_after_seconds: int,
) -> ConnectorStatus:
    """Status is derived from last_seen_at — the client-reported status is never trusted."""
    if stored_status in REVOKED_CONNECTOR_STATUSES:
        return ConnectorStatus.REVOKED
    if stored_status in DISABLED_CONNECTOR_STATUSES:
        return ConnectorStatus.DISABLED
    if last_seen_at is None:
        return ConnectorStatus.REGISTERED
    age = (now - last_seen_at).total_seconds()
    if age <= online_window_seconds:
        return ConnectorStatus.ONLINE
    if age <= offline_after_seconds:
        return ConnectorStatus.DEGRADED
    return ConnectorStatus.OFFLINE


@dataclass(frozen=True, slots=True)
class ConnectorContext:
    """Authenticated machine identity + tenant, resolved server-side from the token."""

    connector_id: str
    organization_id: str
    credential_id: str
    connector_name: str
    scope: str | None  # raw stored value (contract field `scope`)
    scopes: frozenset[Scope] = field(default_factory=frozenset)  # effective, parsed
