"""Connector API payloads — field names follow GATEWAY_API_CONTRACT.md (camelCase)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class ConnectorIdentityResponse(BaseModel):
    connectorId: str
    organizationId: str
    connectorName: str
    scope: str | None
    status: Literal["authenticated"] = "authenticated"
    # v1.1 (additive): effective scopes after legacy expansion
    scopes: list[str] = []


class HeartbeatRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    version: str | None = Field(default=None, min_length=1, max_length=40)
    queueDepth: int | None = Field(default=None, ge=0, le=10_000_000)
    diskUsagePercent: float | None = Field(default=None, ge=0, le=100)
    # Reported by the client for diagnostics only — never used as the effective status.
    status: str | None = Field(default=None, max_length=32)
    devicesDetected: int | None = Field(default=None, ge=0, le=100_000)
    # Accepted only to be *rejected* when it diverges from the token (cross-tenant guard).
    organizationId: Any = Field(
        default=None, validation_alias=AliasChoices("organizationId", "organization_id")
    )


class HeartbeatResponse(BaseModel):
    accepted: bool
    serverTime: datetime
    connectorId: str
    status: str
