"""DICOM metadata → Study / Series / Instance domain records.

Independent of persistence. `to_*_row()` prepares the future mapping to the
Imaging Core tables (`imaging_studies`, `imaging_series`, `imaging_instances`,
column names from src/types/imaging.ts). Nothing is written to those tables
yet: compatibility with the Imaging Core must be validated first
(docs/DICOM_PIPELINE.md).

Identity is exclusively UID-based. The original file name is never used as
identity and is not carried (it may itself contain PHI).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.dicom.metadata import DicomMetadata
from app.dicom.validator import ValidationResult, ValidationStatus


class NotIngestable(ValueError):
    """Raised when an INVALID file is offered for domain mapping."""


@dataclass(frozen=True, slots=True)
class StudyRecord:
    organization_id: uuid.UUID
    study_instance_uid: str
    accession_number: str | None  # PHI-adjacent
    study_date: date | None
    study_date_raw: str | None
    study_time_raw: str | None
    study_description: str | None  # free text, may carry PHI
    modality: str | None
    patient_id_raw: str | None  # PHI
    patient_name_raw: str | None  # PHI
    patient_birth_date_raw: str | None  # PHI
    patient_sex_raw: str | None  # PHI
    source: str = "dicom"


@dataclass(frozen=True, slots=True)
class SeriesRecord:
    organization_id: uuid.UUID
    study_instance_uid: str
    series_instance_uid: str
    series_number: int | None
    series_description: str | None
    modality: str | None
    laterality: str | None
    body_part: str | None


@dataclass(frozen=True, slots=True)
class InstanceRecord:
    organization_id: uuid.UUID
    series_instance_uid: str
    sop_instance_uid: str
    sop_class_uid: str | None
    instance_number: int | None
    transfer_syntax_uid: str | None
    rows: int | None
    columns: int | None
    number_of_frames: int | None
    photometric_interpretation: str | None
    bits_allocated: int | None
    bits_stored: int | None
    image_laterality: str | None
    storage_key: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class ImagingGraph:
    study: StudyRecord
    series: SeriesRecord
    instance: InstanceRecord


def parse_dicom_date(raw: str | None) -> date | None:
    """Parse DA (YYYYMMDD). Malformed → None; the raw value is kept separately."""
    if raw is None or len(raw) != 8 or not raw.isdigit():
        return None
    try:
        return date(int(raw[:4]), int(raw[4:6]), int(raw[6:]))
    except ValueError:
        return None


def build_imaging_graph(
    metadata: DicomMetadata,
    validation: ValidationResult,
    *,
    organization_id: uuid.UUID,
    storage_key: str,
    sha256: str,
    size_bytes: int,
) -> ImagingGraph:
    if validation.status is ValidationStatus.INVALID:
        raise NotIngestable("An INVALID DICOM file cannot be mapped to Study/Series/Instance.")
    ids = metadata.identifiers
    # Guaranteed by validation (required UIDs present and usable).
    assert ids.study_instance_uid and ids.series_instance_uid and ids.sop_instance_uid  # noqa: S101

    study = StudyRecord(
        organization_id=organization_id,
        study_instance_uid=ids.study_instance_uid,
        accession_number=metadata.patient.accession_number,
        study_date=parse_dicom_date(metadata.clinical_text.study_date),
        study_date_raw=metadata.clinical_text.study_date,
        study_time_raw=metadata.clinical_text.study_time,
        study_description=metadata.clinical_text.study_description,
        modality=metadata.series.modality,
        patient_id_raw=metadata.patient.patient_id,
        patient_name_raw=metadata.patient.patient_name,
        patient_birth_date_raw=metadata.patient.patient_birth_date,
        patient_sex_raw=metadata.patient.patient_sex,
    )
    series = SeriesRecord(
        organization_id=organization_id,
        study_instance_uid=ids.study_instance_uid,
        series_instance_uid=ids.series_instance_uid,
        series_number=metadata.series.series_number,
        series_description=metadata.clinical_text.series_description,
        modality=metadata.series.modality,
        laterality=metadata.series.laterality or metadata.instance.image_laterality,
        body_part=metadata.series.body_part_examined,
    )
    img = metadata.image
    instance = InstanceRecord(
        organization_id=organization_id,
        series_instance_uid=ids.series_instance_uid,
        sop_instance_uid=ids.sop_instance_uid,
        sop_class_uid=ids.sop_class_uid,
        instance_number=metadata.instance.instance_number,
        transfer_syntax_uid=ids.transfer_syntax_uid,
        rows=img.rows,
        columns=img.columns,
        number_of_frames=img.number_of_frames,
        photometric_interpretation=img.photometric_interpretation,
        bits_allocated=img.bits_allocated,
        bits_stored=img.bits_stored,
        image_laterality=metadata.instance.image_laterality,
        storage_key=storage_key,
        sha256=sha256,
        size_bytes=size_bytes,
    )
    return ImagingGraph(study=study, series=series, instance=instance)


# ------------------------------------------------ future Imaging Core mapping


def to_imaging_study_row(study: StudyRecord) -> dict[str, Any]:
    return {
        "organization_id": study.organization_id,
        "study_instance_uid": study.study_instance_uid,
        "accession_number": study.accession_number,
        "study_date": study.study_date,
        "study_time": study.study_time_raw,
        "study_description": study.study_description,
        "modality": study.modality,
        "source": study.source,
        "status": "received",
        "patient_id_raw": study.patient_id_raw,
        "patient_name_raw": study.patient_name_raw,
        "patient_birth_date_raw": study.patient_birth_date_raw,
        "patient_sex_raw": study.patient_sex_raw,
    }


def to_imaging_series_row(series: SeriesRecord, study_id: uuid.UUID) -> dict[str, Any]:
    return {
        "organization_id": series.organization_id,
        "study_id": study_id,
        "series_instance_uid": series.series_instance_uid,
        "series_number": series.series_number,
        "series_description": series.series_description,
        "modality": series.modality,
        "body_part": series.body_part,
        "laterality": series.laterality,
    }


def to_imaging_instance_row(
    instance: InstanceRecord, study_id: uuid.UUID, series_id: uuid.UUID
) -> dict[str, Any]:
    return {
        "organization_id": instance.organization_id,
        "study_id": study_id,
        "series_id": series_id,
        "sop_instance_uid": instance.sop_instance_uid,
        "sop_class_uid": instance.sop_class_uid,
        "instance_number": instance.instance_number,
        "storage_path": instance.storage_key,
        "original_filename": None,  # never derived from the (possibly PHI) file name
        "mime_type": "application/dicom",
        "transfer_syntax_uid": instance.transfer_syntax_uid,
        "rows": instance.rows,
        "columns": instance.columns,
        "photometric_interpretation": instance.photometric_interpretation,
        "bits_allocated": instance.bits_allocated,
        "bits_stored": instance.bits_stored,
        "number_of_frames": instance.number_of_frames,
        "metadata": {"sha256": instance.sha256, "size_bytes": instance.size_bytes},
    }
