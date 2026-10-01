"""Imaging processing vocabulary and conservative normalizations (no heavy imports).

Everything here is pure and shared by the worker, the ingestion trigger and the
Viewer API. Normalizations never guess: when metadata is insufficient the answer
is UNKNOWN. Manufacturer is metadata, never a rule input; file names are never used.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum

PIPELINE_NAME = "ocular-imaging"
PIPELINE_VERSION = 1  # bump → new derivatives (old ones kept)
RENDERER_VERSION = 1  # bump when pixel output changes for the same pipeline


class Classification(StrEnum):
    RENDERABLE_2D = "RENDERABLE_2D"
    MULTIFRAME = "MULTIFRAME"
    DOCUMENT = "DOCUMENT"
    UNSUPPORTED = "UNSUPPORTED"


class DerivativeType(StrEnum):
    THUMBNAIL = "THUMBNAIL"
    PREVIEW = "PREVIEW"
    # contract only (not materialized in pipeline v1)
    VIEWER = "VIEWER"
    FRAME = "FRAME"
    MANIFEST = "MANIFEST"


class ProcessingStatus(StrEnum):
    """API-facing status of an instance (and, aggregated, of a study)."""

    RECEIVED = "RECEIVED"  # intent recorded, original not confirmed in storage yet
    STORED = "STORED"  # original stored; not processed yet
    PROCESSING = "PROCESSING"
    READY = "READY"
    WARNING = "WARNING"  # derivatives exist, with a documented caveat
    FAILED = "FAILED"
    UNSUPPORTED = "UNSUPPORTED"  # not renderable by this pipeline (original still available)


# stored in imaging_instances.processing_status (subset of ProcessingStatus)
TERMINAL_PROCESSING = {
    ProcessingStatus.READY,
    ProcessingStatus.WARNING,
    ProcessingStatus.FAILED,
    ProcessingStatus.UNSUPPORTED,
}


def instance_processing_status(
    storage_status: str | None, processing_status: str | None
) -> ProcessingStatus:
    """Maps internal columns to the API vocabulary."""
    if processing_status:
        return ProcessingStatus(processing_status)
    if storage_status == "stored" or storage_status is None:
        # NULL storage_status = legacy row written by the frontend (object elsewhere)
        return ProcessingStatus.STORED
    return ProcessingStatus.RECEIVED


def aggregate_status(statuses: Iterable[ProcessingStatus]) -> ProcessingStatus | None:
    """Study/series status: in-progress wins; all READY → READY; some usable → WARNING;
    only failures → FAILED; otherwise UNSUPPORTED. Empty → None."""
    values = list(statuses)
    if not values:
        return None
    in_progress = {ProcessingStatus.RECEIVED, ProcessingStatus.STORED, ProcessingStatus.PROCESSING}
    if any(v in in_progress for v in values):
        return ProcessingStatus.PROCESSING
    if all(v is ProcessingStatus.READY for v in values):
        return ProcessingStatus.READY
    if any(v in (ProcessingStatus.READY, ProcessingStatus.WARNING) for v in values):
        return ProcessingStatus.WARNING
    if any(v is ProcessingStatus.FAILED for v in values):
        return ProcessingStatus.FAILED
    return ProcessingStatus.UNSUPPORTED


# ------------------------------------------------------------------ clinical modality


class ClinicalModality(StrEnum):
    OCT = "OCT"
    FUNDUS = "FUNDUS"
    VISUAL_FIELD = "VISUAL_FIELD"
    TOPOGRAPHY = "TOPOGRAPHY"
    TOMOGRAPHY = "TOMOGRAPHY"  # reserved: no DICOM rule identifies it safely yet
    ANGIOGRAPHY = "ANGIOGRAPHY"  # reserved: no DICOM rule identifies it safely yet
    BIOMETRY = "BIOMETRY"
    DOCUMENT = "DOCUMENT"
    UNKNOWN = "UNKNOWN"


_SOP = "1.2.840.10008.5.1.4.1.1."
SOP_CLASS_MODALITY: dict[str, ClinicalModality] = {
    _SOP + "77.1.5.4": ClinicalModality.OCT,  # Ophthalmic Tomography Image
    _SOP + "77.1.5.7": ClinicalModality.OCT,  # Ophthalmic OCT En Face Image
    _SOP + "77.1.5.8": ClinicalModality.OCT,  # Ophthalmic OCT B-scan Volume Analysis
    _SOP + "81.1": ClinicalModality.OCT,  # Ophthalmic Thickness Map (OCT-derived)
    _SOP + "77.1.5.1": ClinicalModality.FUNDUS,  # Ophthalmic Photography 8 Bit
    _SOP + "77.1.5.2": ClinicalModality.FUNDUS,  # Ophthalmic Photography 16 Bit
    _SOP + "77.1.5.5": ClinicalModality.FUNDUS,  # Wide Field OP Stereographic Projection
    _SOP + "77.1.5.6": ClinicalModality.FUNDUS,  # Wide Field OP 3D Coordinates
    _SOP + "80.1": ClinicalModality.VISUAL_FIELD,  # Visual Field Static Perimetry Meas.
    _SOP + "82.1": ClinicalModality.TOPOGRAPHY,  # Corneal Topography Map
    _SOP + "78.7": ClinicalModality.BIOMETRY,  # Ophthalmic Axial Measurements
    _SOP + "78.8": ClinicalModality.BIOMETRY,  # Intraocular Lens Calculations
    _SOP + "104.1": ClinicalModality.DOCUMENT,  # Encapsulated PDF
    _SOP + "104.2": ClinicalModality.DOCUMENT,  # Encapsulated CDA
}
DICOM_MODALITY: dict[str, ClinicalModality] = {
    "OPT": ClinicalModality.OCT,  # Ophthalmic Tomography
    "OP": ClinicalModality.FUNDUS,  # Ophthalmic Photography (see DICOM_RENDERING_SUPPORT.md)
    "OPV": ClinicalModality.VISUAL_FIELD,  # Ophthalmic Visual Field
    "OAM": ClinicalModality.BIOMETRY,  # Ophthalmic Axial Measurements
    "IOL": ClinicalModality.BIOMETRY,  # Intraocular Lens Data
    "DOC": ClinicalModality.DOCUMENT,  # Document
}


def normalize_clinical_modality(
    dicom_modality: str | None, sop_class_uid: str | None
) -> ClinicalModality:
    """SOP Class first (most specific), then the Modality code. Never the manufacturer,
    never the file name. Anything else (OT, SC with OT, CT, ...) → UNKNOWN."""
    if sop_class_uid and sop_class_uid in SOP_CLASS_MODALITY:
        return SOP_CLASS_MODALITY[sop_class_uid]
    if dicom_modality and dicom_modality.strip().upper() in DICOM_MODALITY:
        return DICOM_MODALITY[dicom_modality.strip().upper()]
    return ClinicalModality.UNKNOWN


# ------------------------------------------------------------------ laterality


class Laterality(StrEnum):
    OD = "OD"  # right eye
    OS = "OS"  # left eye
    OU = "OU"  # both eyes in the same image/series (DICOM "B")
    UNKNOWN = "UNKNOWN"


_LATERALITY = {"R": Laterality.OD, "L": Laterality.OS, "B": Laterality.OU}


def normalize_laterality(*values: str | None) -> Laterality:
    """First present value among (ImageLaterality, Laterality) as given by DICOM:
    R → OD, L → OS, B → OU; U (unpaired), anything else or absent → UNKNOWN."""
    for value in values:
        if value and value.strip():
            return _LATERALITY.get(value.strip().upper(), Laterality.UNKNOWN)
    return Laterality.UNKNOWN
