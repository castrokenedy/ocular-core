"""Synthetic DICOM generator for the Local Lab — NO real patient data.

Every file gets fresh, valid UIDs (pydicom's documented example root), so each
generated file is a new instance. `uids_from` reuses the Study/Series/SOP UIDs of
an existing file: with a different `pixel_seed` this reproduces the
"same SOPInstanceUID, different content" conflict on purpose.

The identity is fictitious and flagged as such (PatientIdentityRemoved=YES,
DeidentificationMethod). (scripts/synthetic_dicom.py keeps the fixed-UID
fixtures used by the unit tests.)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pydicom
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import UID, ExplicitVRLittleEndian, generate_uid

UID_PREFIX = "1.2.826.0.1.3680043.8.498."  # pydicom's example root: never a real device
OPHTHALMIC_TOMOGRAPHY = "1.2.840.10008.5.1.4.1.1.77.1.5.4"
SECONDARY_CAPTURE_MULTIFRAME_GRAY = "1.2.840.10008.5.1.4.1.1.7.3"
SYNTHETIC_MARK = "SYNTHETIC TEST DATA - NO REAL PATIENT"


@dataclass(frozen=True, slots=True)
class SyntheticUids:
    study_instance_uid: str
    series_instance_uid: str
    sop_instance_uid: str

    @classmethod
    def fresh(cls) -> SyntheticUids:
        return cls(
            generate_uid(prefix=UID_PREFIX),
            generate_uid(prefix=UID_PREFIX),
            generate_uid(prefix=UID_PREFIX),
        )

    @classmethod
    def from_file(cls, path: Path) -> SyntheticUids:
        ds = pydicom.dcmread(path, stop_before_pixels=True)
        return cls(str(ds.StudyInstanceUID), str(ds.SeriesInstanceUID), str(ds.SOPInstanceUID))


def _pixels(rows: int, columns: int, frames: int, seed: int) -> bytes:
    """Deterministic 8-bit gradient; `seed` changes the content (and the SHA-256)."""
    frame = bytes((x + y + seed) % 256 for y in range(rows) for x in range(columns))
    return frame * frames


def write_test_dicom(
    path: Path,
    *,
    uids: SyntheticUids | None = None,
    frames: int = 1,
    rows: int = 64,
    columns: int = 64,
    pixel_seed: int = 0,
    instance_number: int = 1,
) -> SyntheticUids:
    uids = uids or SyntheticUids.fresh()
    sop_class = OPHTHALMIC_TOMOGRAPHY if frames > 1 else SECONDARY_CAPTURE_MULTIFRAME_GRAY

    ds = Dataset()
    ds.PatientName = "OCULAR^SYNTHETIC^TEST"
    ds.PatientID = "SYNTHETIC-0001"
    ds.IssuerOfPatientID = "OCULAR-LOCAL-LAB"
    ds.PatientBirthDate = "19000101"
    ds.PatientSex = "O"
    ds.PatientIdentityRemoved = "YES"
    ds.DeidentificationMethod = SYNTHETIC_MARK
    ds.AccessionNumber = "SYNTHETIC-ACC-1"
    ds.StudyInstanceUID = uids.study_instance_uid
    ds.SeriesInstanceUID = uids.series_instance_uid
    ds.SOPInstanceUID = uids.sop_instance_uid
    ds.SOPClassUID = sop_class
    ds.StudyDate = "20260101"
    ds.StudyTime = "120000"
    ds.StudyDescription = SYNTHETIC_MARK
    ds.SeriesDescription = SYNTHETIC_MARK
    ds.SeriesNumber = 1
    ds.InstanceNumber = instance_number
    ds.Modality = "OPT"
    ds.Laterality = "R"
    ds.ImageLaterality = "R"
    ds.Manufacturer = "OCULAR-SYNTHETIC"
    ds.ManufacturerModelName = "SYNTH-OCT-LAB"
    ds.SoftwareVersions = "ocular-local-lab"
    ds.Rows = rows
    ds.Columns = columns
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 8
    ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    if frames > 1:
        ds.NumberOfFrames = frames
    ds.PixelData = _pixels(rows, columns, frames, pixel_seed)

    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = UID(sop_class)
    meta.MediaStorageSOPInstanceUID = UID(uids.sop_instance_uid)
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    meta.ImplementationClassUID = UID(f"{UID_PREFIX}77.99")
    meta.ImplementationVersionName = "OCULAR_LAB_1"
    ds.file_meta = meta
    ds.preamble = b"\x00" * 128
    ds.save_as(path, enforce_file_format=True)
    return uids
