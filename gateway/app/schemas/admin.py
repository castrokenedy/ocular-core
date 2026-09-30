"""Admin API payloads.

Rows keep the snake_case shape of the frontend types (src/types/connector.ts)
so the admin UI can consume them unchanged — except `token_hash`, which the
Python Gateway never returns.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.connectors.scopes import parse_scopes


class RegisterConnectorRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    siteId: str | None = Field(default=None, max_length=120)
    unitName: str | None = Field(default=None, max_length=120)
    version: str | None = Field(default=None, max_length=40)
    scopes: list[str] | None = None
    expiresAt: datetime | None = None

    @field_validator("expiresAt")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("expiresAt must include a timezone")
        return value


class IssueCredentialRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    scopes: list[str] | None = None
    expiresAt: datetime | None = None

    @field_validator("expiresAt")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("expiresAt must include a timezone")
        return value


class ConnectorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    site_id: str | None
    unit_name: str | None
    version: str | None
    status: str | None
    queue_depth: int | None
    disk_usage: float | None
    devices_detected: int | None
    last_seen_at: datetime | None
    registered_at: datetime | None
    metadata: dict[str, Any] | None = Field(validation_alias="metadata_")
    created_at: datetime
    updated_at: datetime | None
    effective_status: str | None = None


class CredentialOut(BaseModel):
    """No token, no token_hash — only what is needed to identify/manage it."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connector_id: uuid.UUID
    token_prefix: str | None
    scope: str | None
    status: str | None
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    expires_at: datetime | None
    scopes: list[str] = []
    effective_status: str = "active"

    @classmethod
    def build(cls, credential: Any, *, legacy_ingest_enabled: bool) -> CredentialOut:
        out = cls.model_validate(credential)
        out.scopes = sorted(
            s.value for s in parse_scopes(out.scope, legacy_ingest_enabled=legacy_ingest_enabled)
        )
        if out.status != "active" or out.revoked_at is not None:
            out.effective_status = "revoked"
        elif out.expires_at is not None and out.expires_at <= datetime.now(UTC):
            out.effective_status = "expired"
        return out


class ConnectorListResponse(BaseModel):
    connectors: list[ConnectorOut]


class ConnectorResponse(BaseModel):
    connector: ConnectorOut


class RegisterConnectorResponse(BaseModel):
    connector: ConnectorOut
    credential: CredentialOut
    token: str = Field(description="Plaintext token — returned ONLY in this response.")


class CredentialListResponse(BaseModel):
    credentials: list[CredentialOut]


class IssueCredentialResponse(BaseModel):
    credential: CredentialOut
    token: str = Field(description="Plaintext token — returned ONLY in this response.")


class RevokeConnectorResponse(BaseModel):
    revoked: bool
    connectorId: str
    credentialsRevoked: int


class RevokeCredentialResponse(BaseModel):
    revoked: bool
    credentialId: str
