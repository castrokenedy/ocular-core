"""Imaging Core tables (migration 0005). Column names follow src/types/imaging.ts.

`imaging_instances.storage_path` is the Imaging Core's name for the object key;
the Gateway additions (sha256, size_bytes, storage_*) are nullable so rows
written by the frontend keep working.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import BigInteger, Date, DateTime, Float, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, new_uuid

STUDY_UID_INDEX = "imaging_studies_uid_uniq"
SERIES_UID_INDEX = "imaging_series_uid_uniq"
SOP_UID_INDEX = "imaging_instances_sop_uniq"


class ImagingStudy(Base):
    __tablename__ = "imaging_studies"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    patient_id: Mapped[uuid.UUID | None] = mapped_column()
    exam_id: Mapped[uuid.UUID | None] = mapped_column()
    device_id: Mapped[uuid.UUID | None] = mapped_column()
    study_instance_uid: Mapped[str | None] = mapped_column(Text)
    accession_number: Mapped[str | None] = mapped_column(Text)
    study_date: Mapped[date | None] = mapped_column(Date)
    study_time: Mapped[str | None] = mapped_column(Text)
    study_description: Mapped[str | None] = mapped_column(Text)
    modality: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, server_default="upload")
    status: Mapped[str] = mapped_column(Text, server_default="received")
    match_result: Mapped[str | None] = mapped_column(Text)
    match_confidence: Mapped[float | None] = mapped_column(Float)
    patient_name_raw: Mapped[str | None] = mapped_column(Text)
    patient_id_raw: Mapped[str | None] = mapped_column(Text)
    patient_birth_date_raw: Mapped[str | None] = mapped_column(Text)
    patient_sex_raw: Mapped[str | None] = mapped_column(Text)
    metadata_: Mapped[dict[str, Any] | None] = mapped_column("metadata", server_default="{}")
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ImagingSeries(Base):
    __tablename__ = "imaging_series"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    study_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("imaging_studies.id", ondelete="CASCADE")
    )
    series_instance_uid: Mapped[str | None] = mapped_column(Text)
    series_number: Mapped[int | None] = mapped_column(Integer)
    series_description: Mapped[str | None] = mapped_column(Text)
    modality: Mapped[str | None] = mapped_column(Text)
    body_part: Mapped[str | None] = mapped_column(Text)
    laterality: Mapped[str | None] = mapped_column(Text)
    instance_count: Mapped[int] = mapped_column(Integer, server_default="0")
    metadata_: Mapped[dict[str, Any] | None] = mapped_column("metadata", server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ImagingInstance(Base):
    __tablename__ = "imaging_instances"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    study_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("imaging_studies.id", ondelete="CASCADE")
    )
    series_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("imaging_series.id", ondelete="CASCADE")
    )
    sop_instance_uid: Mapped[str | None] = mapped_column(Text)
    sop_class_uid: Mapped[str | None] = mapped_column(Text)
    instance_number: Mapped[int | None] = mapped_column(Integer)
    storage_path: Mapped[str] = mapped_column(Text)
    original_filename: Mapped[str | None] = mapped_column(Text)
    mime_type: Mapped[str | None] = mapped_column(Text)
    transfer_syntax_uid: Mapped[str | None] = mapped_column(Text)
    rows: Mapped[int | None] = mapped_column(Integer)
    columns: Mapped[int | None] = mapped_column(Integer)
    photometric_interpretation: Mapped[str | None] = mapped_column(Text)
    bits_allocated: Mapped[int | None] = mapped_column(Integer)
    bits_stored: Mapped[int | None] = mapped_column(Integer)
    number_of_frames: Mapped[int | None] = mapped_column(Integer)
    metadata_: Mapped[dict[str, Any] | None] = mapped_column("metadata", server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Gateway additions (migration 0005).
    sha256: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    storage_provider: Mapped[str | None] = mapped_column(Text)
    storage_bucket: Mapped[str | None] = mapped_column(Text)
    storage_status: Mapped[str | None] = mapped_column(Text)
    stored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Imaging processing (migration 0006). NULL = not processed yet.
    processing_status: Mapped[str | None] = mapped_column(Text)
    processing_classification: Mapped[str | None] = mapped_column(Text)
    processing_error_code: Mapped[str | None] = mapped_column(Text)
    processing_pipeline_version: Mapped[int | None] = mapped_column(Integer)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processing_metadata: Mapped[dict[str, Any] | None] = mapped_column()


class ImagingDerivative(Base):
    """A versioned product of an immutable original (never replaces it)."""

    __tablename__ = "imaging_derivatives"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE")
    )
    instance_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("imaging_instances.id", ondelete="CASCADE")
    )
    study_id: Mapped[uuid.UUID] = mapped_column()
    series_id: Mapped[uuid.UUID] = mapped_column()
    derivative_type: Mapped[str] = mapped_column(Text)
    mime_type: Mapped[str] = mapped_column(Text)
    storage_key: Mapped[str] = mapped_column(Text)
    storage_provider: Mapped[str] = mapped_column(Text)
    storage_bucket: Mapped[str | None] = mapped_column(Text)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    frame_index: Mapped[int | None] = mapped_column(Integer)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    source_sha256: Mapped[str] = mapped_column(Text)
    derivative_sha256: Mapped[str] = mapped_column(Text)
    pipeline_name: Mapped[str] = mapped_column(Text)
    pipeline_version: Mapped[int] = mapped_column(Integer)
    renderer_version: Mapped[int] = mapped_column(Integer)
    rendering_params: Mapped[dict[str, Any] | None] = mapped_column(server_default="{}")
    status: Mapped[str] = mapped_column(Text, server_default="READY")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ImagingWorker(Base):
    """Heartbeat registry of imaging workers (health without an HTTP server)."""

    __tablename__ = "imaging_workers"

    worker_id: Mapped[str] = mapped_column(Text, primary_key=True)
    hostname: Mapped[str | None] = mapped_column(Text)
    pipeline_version: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    jobs_processed: Mapped[int] = mapped_column(Integer, server_default="0")
    status: Mapped[str] = mapped_column(Text, server_default="running")
