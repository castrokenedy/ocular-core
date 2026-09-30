"""Structured DICOM metadata extraction.

Separation (PHI minimization):
  * `DicomIdentifiers`       required technical identity (UIDs) — safe to log
  * `PatientPhi`             PatientID/Name/BirthDate/Sex, IssuerOfPatientID,
                             AccessionNumber — NEVER logged; masked in repr
  * `ClinicalText`           free-text / dates that may carry PHI
                             (Study/Series descriptions, StudyDate/Time)
  * study/series/instance/equipment/image blocks — technical metadata

Values are extracted as-is (trimmed strings). Nothing is corrected; a missing
optional attribute is simply `None`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any

from pydicom.dataset import Dataset
from pydicom.multival import MultiValue


def _text(ds: Dataset, keyword: str) -> str | None:
    value = ds.get(keyword)
    if value is None:
        return None
    if isinstance(value, MultiValue):
        text = "\\".join(str(v).strip() for v in value)
    else:
        text = str(value).strip()
    return text or None


def _int(ds: Dataset, keyword: str) -> int | None:
    value = ds.get(keyword)
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _multi(ds: Dataset, keyword: str) -> list[str] | None:
    value = ds.get(keyword)
    if value is None or value == "":
        return None
    items = list(value) if isinstance(value, MultiValue) else [value]
    cleaned = [str(v).strip() for v in items if str(v).strip()]
    return cleaned or None


def _meta_text(ds: Dataset, keyword: str) -> str | None:
    meta = getattr(ds, "file_meta", None)
    return _text(meta, keyword) if meta is not None else None


class _Masked:
    """repr/str never reveal the values of PHI containers."""

    def __repr__(self) -> str:
        present = [f.name for f in fields(self) if getattr(self, f.name) is not None]  # type: ignore[arg-type]
        return f"{type(self).__name__}(<redacted: {', '.join(present) or 'empty'}>)"

    __str__ = __repr__


@dataclass(frozen=True, slots=True)
class DicomIdentifiers:
    study_instance_uid: str | None
    series_instance_uid: str | None
    sop_instance_uid: str | None
    sop_class_uid: str | None
    transfer_syntax_uid: str | None
    media_storage_sop_instance_uid: str | None
    media_storage_sop_class_uid: str | None


@dataclass(frozen=True, slots=True, repr=False)
class PatientPhi(_Masked):
    patient_id: str | None
    issuer_of_patient_id: str | None
    patient_name: str | None
    patient_birth_date: str | None
    patient_sex: str | None
    accession_number: str | None


@dataclass(frozen=True, slots=True, repr=False)
class ClinicalText(_Masked):
    study_date: str | None
    study_time: str | None
    study_description: str | None
    series_description: str | None


@dataclass(frozen=True, slots=True)
class SeriesInfo:
    series_number: int | None
    modality: str | None
    laterality: str | None
    body_part_examined: str | None


@dataclass(frozen=True, slots=True)
class InstanceInfo:
    instance_number: int | None
    image_laterality: str | None


@dataclass(frozen=True, slots=True)
class EquipmentInfo:
    manufacturer: str | None
    manufacturer_model_name: str | None
    device_serial_number: str | None
    station_name: str | None
    software_versions: list[str] | None


@dataclass(frozen=True, slots=True)
class ImageInfo:
    rows: int | None
    columns: int | None
    number_of_frames: int | None
    photometric_interpretation: str | None
    bits_allocated: int | None
    bits_stored: int | None


@dataclass(frozen=True, slots=True)
class DicomMetadata:
    identifiers: DicomIdentifiers
    patient: PatientPhi
    clinical_text: ClinicalText
    series: SeriesInfo
    instance: InstanceInfo
    equipment: EquipmentInfo
    image: ImageInfo

    def safe_summary(self) -> dict[str, Any]:
        """Everything except PatientPhi and ClinicalText (default CLI/API output)."""
        return {
            "identifiers": asdict(self.identifiers),
            "series": asdict(self.series),
            "instance": asdict(self.instance),
            "equipment": asdict(self.equipment),
            "image": asdict(self.image),
        }

    def sensitive(self) -> dict[str, Any]:
        """PHI + clinical free text. Only for explicit, audited use."""
        return {
            "patient": {f.name: getattr(self.patient, f.name) for f in fields(self.patient)},
            "clinical_text": {
                f.name: getattr(self.clinical_text, f.name) for f in fields(self.clinical_text)
            },
        }

    def log_fields(self, sha256: str | None = None) -> dict[str, Any]:
        """Minimal technical fields allowed in logs: UIDs, modality, checksum."""
        out: dict[str, Any] = {
            "study_instance_uid": self.identifiers.study_instance_uid,
            "series_instance_uid": self.identifiers.series_instance_uid,
            "sop_instance_uid": self.identifiers.sop_instance_uid,
            "sop_class_uid": self.identifiers.sop_class_uid,
            "modality": self.series.modality,
        }
        if sha256:
            out["sha256"] = sha256
        return out


def extract_metadata(ds: Dataset) -> DicomMetadata:
    return DicomMetadata(
        identifiers=DicomIdentifiers(
            study_instance_uid=_text(ds, "StudyInstanceUID"),
            series_instance_uid=_text(ds, "SeriesInstanceUID"),
            sop_instance_uid=_text(ds, "SOPInstanceUID"),
            sop_class_uid=_text(ds, "SOPClassUID"),
            transfer_syntax_uid=_meta_text(ds, "TransferSyntaxUID"),
            media_storage_sop_instance_uid=_meta_text(ds, "MediaStorageSOPInstanceUID"),
            media_storage_sop_class_uid=_meta_text(ds, "MediaStorageSOPClassUID"),
        ),
        patient=PatientPhi(
            patient_id=_text(ds, "PatientID"),
            issuer_of_patient_id=_text(ds, "IssuerOfPatientID"),
            patient_name=_text(ds, "PatientName"),
            patient_birth_date=_text(ds, "PatientBirthDate"),
            patient_sex=_text(ds, "PatientSex"),
            accession_number=_text(ds, "AccessionNumber"),
        ),
        clinical_text=ClinicalText(
            study_date=_text(ds, "StudyDate"),
            study_time=_text(ds, "StudyTime"),
            study_description=_text(ds, "StudyDescription"),
            series_description=_text(ds, "SeriesDescription"),
        ),
        series=SeriesInfo(
            series_number=_int(ds, "SeriesNumber"),
            modality=_text(ds, "Modality"),
            laterality=_text(ds, "Laterality"),
            body_part_examined=_text(ds, "BodyPartExamined"),
        ),
        instance=InstanceInfo(
            instance_number=_int(ds, "InstanceNumber"),
            image_laterality=_text(ds, "ImageLaterality"),
        ),
        equipment=EquipmentInfo(
            manufacturer=_text(ds, "Manufacturer"),
            manufacturer_model_name=_text(ds, "ManufacturerModelName"),
            device_serial_number=_text(ds, "DeviceSerialNumber"),
            station_name=_text(ds, "StationName"),
            software_versions=_multi(ds, "SoftwareVersions"),
        ),
        image=ImageInfo(
            rows=_int(ds, "Rows"),
            columns=_int(ds, "Columns"),
            number_of_frames=_int(ds, "NumberOfFrames"),
            photometric_interpretation=_text(ds, "PhotometricInterpretation"),
            bits_allocated=_int(ds, "BitsAllocated"),
            bits_stored=_int(ds, "BitsStored"),
        ),
    )
