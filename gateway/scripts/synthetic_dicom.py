"""Synthetic DICOM files for tests and local development — NO real patient data.

    python -m scripts.synthetic_dicom sample.dcm              # single-frame OCT-like
    python -m scripts.synthetic_dicom sample.dcm --frames 3   # multi-frame

All values are fictitious and marked SYNTHETIC. UIDs are fixed (deterministic
bytes → deterministic SHA-256) and live under a test root.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import UID, ExplicitVRLittleEndian

# Fictitious UID root (pydicom's documented example root + test suffix).
UID_ROOT = "1.2.826.0.1.3680043.8.498.77"
STUDY_UID = f"{UID_ROOT}.1"
SERIES_UID = f"{UID_ROOT}.1.2"
SOP_UID = f"{UID_ROOT}.1.2.3"
OPHTHALMIC_TOMOGRAPHY = "1.2.840.10008.5.1.4.1.1.77.1.5.4"
MULTIFRAME_GRAYSCALE = "1.2.840.10008.5.1.4.1.1.7.3"

SYNTHETIC_PATIENT = {
    "PatientName": "SYNTHETIC^PATIENT^ALPHA",
    "PatientID": "SYN-000123",
    "IssuerOfPatientID": "OCULAR-TEST",
    "PatientBirthDate": "19580412",
    "PatientSex": "F",
    "AccessionNumber": "SYN-ACC-0001",
}


def build_dataset(*, frames: int = 1, overrides: dict[str, Any] | None = None) -> Dataset:
    """`overrides`: keyword → value; value `None` deletes the attribute."""
    ds = Dataset()
    for keyword, value in SYNTHETIC_PATIENT.items():
        setattr(ds, keyword, value)
    ds.StudyInstanceUID = STUDY_UID
    ds.SeriesInstanceUID = SERIES_UID
    ds.SOPInstanceUID = SOP_UID
    ds.SOPClassUID = OPHTHALMIC_TOMOGRAPHY if frames > 1 else MULTIFRAME_GRAYSCALE
    ds.StudyDate = "20260929"
    ds.StudyTime = "120000"
    ds.StudyDescription = "SYNTHETIC OCT STUDY"
    ds.SeriesDescription = "SYNTHETIC MACULA CUBE"
    ds.SeriesNumber = 1
    ds.InstanceNumber = 1
    ds.Modality = "OPT"
    ds.Laterality = "R"
    ds.ImageLaterality = "R"
    ds.Manufacturer = "SYNTHETIC-MANUFACTURER"
    ds.ManufacturerModelName = "SYNTH-OCT-1"
    ds.DeviceSerialNumber = "SN-SYNTH-0001"
    ds.StationName = "OCT-TEST-1"
    ds.SoftwareVersions = ["1.0.0", "fw-2.1"]
    ds.Rows = 4
    ds.Columns = 4
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 8
    ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    if frames > 1:
        ds.NumberOfFrames = frames
    ds.PixelData = bytes(range(16)) * frames

    for keyword, value in (overrides or {}).items():
        if value is None:
            if keyword in ds:
                delattr(ds, keyword)
        else:
            setattr(ds, keyword, value)
    return ds


def write_synthetic(
    path: Path,
    *,
    frames: int = 1,
    overrides: dict[str, Any] | None = None,
    file_meta: bool = True,
) -> Path:
    ds = build_dataset(frames=frames, overrides=overrides)
    if file_meta:
        meta = FileMetaDataset()
        meta.MediaStorageSOPClassUID = ds.get("SOPClassUID", MULTIFRAME_GRAYSCALE)
        meta.MediaStorageSOPInstanceUID = UID(str(ds.get("SOPInstanceUID", SOP_UID)))
        meta.TransferSyntaxUID = ExplicitVRLittleEndian
        meta.ImplementationClassUID = UID(f"{UID_ROOT}.99")
        meta.ImplementationVersionName = "OCULAR_SYNTH_1"
        ds.file_meta = meta
        ds.preamble = b"\x00" * 128
        ds.save_as(path, enforce_file_format=True)
    else:
        ds.save_as(path, implicit_vr=True, little_endian=True)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m scripts.synthetic_dicom")
    parser.add_argument("output", type=Path)
    parser.add_argument("--frames", type=int, default=1)
    args = parser.parse_args(argv)
    write_synthetic(args.output, frames=args.frames)
    sys.stdout.write(f"Synthetic DICOM written to {args.output} (no real patient data).\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
