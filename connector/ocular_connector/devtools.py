"""Development tools: synthetic DICOM + a C-ECHO/C-STORE test sender (SCU).

The synthetic identity is fictitious and flagged (PatientIdentityRemoved=YES).
The connector does not import the Gateway: this generator is its own copy.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pydicom
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import UID, ExplicitVRLittleEndian, generate_uid
from pynetdicom import AE
from pynetdicom.sop_class import Verification  # type: ignore[attr-defined]

UID_PREFIX = "1.2.826.0.1.3680043.8.498."  # pydicom's example root: never a real device
SC_MULTIFRAME_GRAY_WORD = "1.2.840.10008.5.1.4.1.1.7.3"
OPHTHALMIC_TOMOGRAPHY = "1.2.840.10008.5.1.4.1.1.77.1.5.4"
SYNTHETIC_MARK = "SYNTHETIC TEST DATA - NO REAL PATIENT"
SYNTHETIC_PHI = ("OCULAR^SYNTHETIC^TEST", "SYNTHETIC-0001", "19000101", "SYNTHETIC-ACC-1")


def synthetic_dataset(
    *,
    study_uid: str | None = None,
    series_uid: str | None = None,
    sop_uid: str | None = None,
    frames: int = 1,
    pixel_seed: int = 0,
    rows: int = 64,
    columns: int = 64,
) -> Dataset:
    ds = Dataset()
    ds.PatientName = SYNTHETIC_PHI[0]
    ds.PatientID = SYNTHETIC_PHI[1]
    ds.IssuerOfPatientID = "OCULAR-LOCAL-LAB"
    ds.PatientBirthDate = SYNTHETIC_PHI[2]
    ds.PatientSex = "O"
    ds.PatientIdentityRemoved = "YES"
    ds.DeidentificationMethod = SYNTHETIC_MARK
    ds.AccessionNumber = SYNTHETIC_PHI[3]
    ds.StudyInstanceUID = study_uid or generate_uid(prefix=UID_PREFIX)
    ds.SeriesInstanceUID = series_uid or generate_uid(prefix=UID_PREFIX)
    ds.SOPInstanceUID = sop_uid or generate_uid(prefix=UID_PREFIX)
    ds.SOPClassUID = OPHTHALMIC_TOMOGRAPHY if frames > 1 else SC_MULTIFRAME_GRAY_WORD
    ds.StudyDate, ds.StudyTime = "20260101", "120000"
    ds.StudyDescription = ds.SeriesDescription = SYNTHETIC_MARK
    ds.SeriesNumber, ds.InstanceNumber = 1, 1
    ds.Modality, ds.Laterality = "OPT", "R"
    ds.Manufacturer, ds.ManufacturerModelName = "OCULAR-SYNTHETIC", "SYNTH-OCT-LAB"
    ds.Rows, ds.Columns = rows, columns
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    if frames > 1:
        ds.NumberOfFrames = frames
    frame = bytes((x + y + pixel_seed) % 256 for y in range(rows) for x in range(columns))
    ds.PixelData = frame * frames
    return ds


def write_part10(ds: Dataset, path: Path) -> Path:
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = UID(str(ds.SOPClassUID))
    meta.MediaStorageSOPInstanceUID = UID(str(ds.SOPInstanceUID))
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    meta.ImplementationClassUID = UID(f"{UID_PREFIX}77.98")
    meta.ImplementationVersionName = "OCULAR_SENDER"
    ds.file_meta = meta
    ds.preamble = b"\x00" * 128
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.save_as(path, enforce_file_format=True)
    return path


def generate_test_dicom(path: Path, **kwargs: Any) -> Path:
    return write_part10(synthetic_dataset(**kwargs), path)


@dataclass(frozen=True, slots=True)
class SendResult:
    associated: bool
    echo_status: int | None
    store_statuses: list[int | None]


def _status(response: Any) -> int | None:
    return int(response.Status) if response is not None and "Status" in response else None


def send_dicom(
    files: list[Path],
    *,
    host: str,
    port: int,
    called_aet: str,
    calling_aet: str = "OCULAR_SENDER",
    echo: bool = True,
) -> SendResult:
    """C-ECHO then one C-STORE per file on a single association (the dataset is
    sent in the file's own transfer syntax; nothing is modified)."""
    ae = AE(ae_title=calling_aet)
    ae.acse_timeout = ae.dimse_timeout = ae.network_timeout = 30
    datasets = [pydicom.dcmread(f) for f in files]
    ae.add_requested_context(Verification)
    for sop_class, syntax in {
        (str(ds.SOPClassUID), str(ds.file_meta.TransferSyntaxUID)) for ds in datasets
    }:
        ae.add_requested_context(sop_class, syntax)
    assoc = ae.associate(host, port, ae_title=called_aet)
    if not assoc.is_established:
        return SendResult(False, None, [])
    try:
        echo_status = _status(assoc.send_c_echo()) if echo else None
        statuses = [_status(assoc.send_c_store(ds)) for ds in datasets]
    finally:
        assoc.release()
    return SendResult(True, echo_status, statuses)


def echo(
    *, host: str, port: int, called_aet: str, calling_aet: str = "OCULAR_SENDER"
) -> int | None:
    return send_dicom([], host=host, port=port, called_aet=called_aet,
                      calling_aet=calling_aet).echo_status  # fmt: skip
