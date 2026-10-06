"""Viewer API DTOs (docs/VIEWER_API_CONTRACT.md). snake_case like the Imaging Core
types of the frontend (src/types/imaging.ts). Never: patient_*_raw, accession
number, credentials, storage keys of originals, full signed URLs in logs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.imaging.vocabulary import (
    ClinicalModality,
    DerivativeType,
    Laterality,
    ProcessingStatus,
)


class Device(BaseModel):
    manufacturer: str | None = None
    model: str | None = None


class TimelineEntry(BaseModel):
    """One cell of the DATE x CLINICAL MODALITY matrix: the series of one study that
    share a clinical modality."""

    study_id: str
    study_instance_uid: str | None
    study_date: date | None
    study_time: str | None
    study_description: str | None
    clinical_modality: ClinicalModality
    dicom_modalities: list[str]
    laterality: Laterality
    lateralities: list[Laterality]
    devices: list[Device]
    processing_status: ProcessingStatus | None
    series_ids: list[str]
    series_count: int
    instance_count: int
    thumbnail_derivative_id: str | None
    has_thumbnail: bool


class Page(BaseModel):
    next_cursor: str | None = Field(description="Opaque; pass as ?cursor= to continue.")
    limit: int


class TimelinePage(Page):
    patient_id: str
    items: list[TimelineEntry]


class StudyDetail(BaseModel):
    id: str
    patient_id: str | None
    exam_id: str | None
    study_instance_uid: str | None
    study_date: date | None
    study_time: str | None
    study_description: str | None
    dicom_modality: str | None
    clinical_modalities: list[ClinicalModality]
    status: str
    match_result: str | None
    processing_status: ProcessingStatus | None
    series_count: int
    instance_count: int
    received_at: datetime
    updated_at: datetime | None


class SeriesSummary(BaseModel):
    id: str
    study_id: str
    series_instance_uid: str | None
    series_number: int | None
    series_description: str | None
    dicom_modality: str | None
    clinical_modality: ClinicalModality
    laterality: Laterality
    device: Device
    instance_count: int
    processing_status: ProcessingStatus | None
    thumbnail_derivative_id: str | None


class SeriesPage(Page):
    items: list[SeriesSummary]


class DerivativeSummary(BaseModel):
    id: str
    derivative_type: DerivativeType
    mime_type: str
    width: int | None
    height: int | None
    frame_index: int | None
    size_bytes: int | None
    derivative_sha256: str
    source_sha256: str
    pipeline_name: str
    pipeline_version: int
    renderer_version: int
    is_current: bool
    created_at: datetime


class InstanceSummary(BaseModel):
    id: str
    series_id: str
    study_id: str
    sop_instance_uid: str | None
    sop_class_uid: str | None
    instance_number: int | None
    rows: int | None
    columns: int | None
    number_of_frames: int | None
    laterality: Laterality
    processing_status: ProcessingStatus
    classification: str | None
    processing_error_code: str | None
    thumbnail_derivative_id: str | None
    preview_derivative_id: str | None


class InstancePage(Page):
    items: list[InstanceSummary]


class InstanceDetail(InstanceSummary):
    transfer_syntax_uid: str | None
    photometric_interpretation: str | None
    bits_allocated: int | None
    bits_stored: int | None
    sha256: str | None
    size_bytes: int | None
    stored_at: datetime | None
    processed_at: datetime | None
    processing_pipeline_version: int | None
    frame_manifest: dict[str, Any] | None
    processing_warnings: list[str]
    imaging_metadata: dict[str, Any] | None
    derivatives: list[DerivativeSummary]


class DerivativeList(BaseModel):
    instance_id: str
    items: list[DerivativeSummary]


class PatientSummary(BaseModel):
    """Clinical identification for the Imaging Workspace — exactly these five fields.

    Source of truth: the OCULAR PostgreSQL (tenant-scoped). Never e-mail, phone,
    status, notes or any other column.
    """

    id: str
    name: str
    medical_record_number: str | None
    dob: date | None
    sex: str | None


class DerivativeAccess(BaseModel):
    derivative_id: str
    derivative_type: DerivativeType
    url: str = Field(description="Temporary signed URL (GET). Do not log or persist it.")
    method: str = "GET"
    expires_at: datetime
    mime_type: str
    width: int | None
    height: int | None
    frame_index: int | None
    derivative_sha256: str
