"""Ingestion API payloads — see GATEWAY_API_CONTRACT.md §5-6."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

IngestionSource = Literal["manual", "upload", "dicom", "dicomweb", "connector", "api"]

# DICOM UI value representation: digits and dots, max 64 chars (PS3.5 §9).
DICOM_UID_PATTERN = r"^[0-9]+(\.[0-9]+)*$"


class CreateIngestionSessionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    studyInstanceUID: str | None = Field(
        default=None,
        max_length=64,
        pattern=DICOM_UID_PATTERN,
        validation_alias=AliasChoices("studyInstanceUID", "studyInstanceUid"),
    )
    expectedInstances: int | None = Field(default=None, ge=0, le=1_000_000)
    source: IngestionSource = "dicom"
    metadata: dict[str, Any] | None = None
    organizationId: Any = Field(
        default=None, validation_alias=AliasChoices("organizationId", "organization_id")
    )

    def normalized(self) -> dict[str, Any]:
        """Canonical form used for the idempotency fingerprint."""
        return {
            "studyInstanceUID": self.studyInstanceUID or None,
            "expectedInstances": self.expectedInstances,
            "source": self.source,
            "metadata": self.metadata or {},
        }


class IngestionSessionOut(BaseModel):
    """Row representation (snake_case) — same shape the TS adapter returns."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connector_id: uuid.UUID | None
    device_id: uuid.UUID | None
    status: str
    idempotency_key: str | None
    study_instance_uid: str | None
    expected_instances: int | None
    received_instances: int
    started_at: datetime
    last_activity_at: datetime | None
    completed_at: datetime | None
    error_code: str | None
    error_message: str | None
    metadata: dict[str, Any] | None = Field(validation_alias="metadata_")
    created_at: datetime
    updated_at: datetime | None


class CreateIngestionSessionResponse(BaseModel):
    session: IngestionSessionOut
    duplicated: bool


class GetIngestionSessionResponse(BaseModel):
    session: IngestionSessionOut


class CompleteIngestionSessionResponse(BaseModel):
    accepted: bool
    sessionId: str
    status: str
    processingJobId: str
    # true when this call replayed an earlier completion (no new job was created)
    duplicated: bool = False
