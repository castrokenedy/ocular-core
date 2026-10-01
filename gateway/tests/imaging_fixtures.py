"""Synthetic DICOM builders with controlled pixel values (no real patient data)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.encaps import encapsulate
from pydicom.uid import (
    UID,
    ExplicitVRLittleEndian,
    JPEGBaseline8Bit,
    JPEGLSLossless,
    RLELossless,
    generate_uid,
)

SC = "1.2.840.10008.5.1.4.1.1.7"
MF_GRAY_WORD = "1.2.840.10008.5.1.4.1.1.7.3"
MF_GRAY_BYTE = "1.2.840.10008.5.1.4.1.1.7.2"
OPT = "1.2.840.10008.5.1.4.1.1.77.1.5.4"
OP8 = "1.2.840.10008.5.1.4.1.1.77.1.5.1"
PDF = "1.2.840.10008.5.1.4.1.1.104.1"
VISUAL_FIELD = "1.2.840.10008.5.1.4.1.1.80.1"
PREFIX = "1.2.826.0.1.3680043.8.498."


def base_dataset(sop_class: str = SC, **attrs: Any) -> Dataset:
    ds = Dataset()
    ds.PatientName = "OCULAR^SYNTHETIC^TEST"
    ds.PatientID = "SYNTHETIC-0001"
    ds.PatientBirthDate = "19000101"
    ds.StudyInstanceUID = generate_uid(prefix=PREFIX)
    ds.SeriesInstanceUID = generate_uid(prefix=PREFIX)
    ds.SOPInstanceUID = generate_uid(prefix=PREFIX)
    ds.SOPClassUID = sop_class
    ds.Modality = "OT"
    for key, value in attrs.items():
        setattr(ds, key, value)
    return ds


def save(ds: Dataset, path: Path, transfer_syntax: UID = ExplicitVRLittleEndian) -> Path:
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = UID(str(ds.SOPClassUID))
    meta.MediaStorageSOPInstanceUID = UID(str(ds.SOPInstanceUID))
    meta.TransferSyntaxUID = transfer_syntax
    meta.ImplementationClassUID = UID(PREFIX + "77.97")
    ds.file_meta = meta
    ds.preamble = b"\x00" * 128
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.save_as(path, enforce_file_format=True)
    return path


def grayscale(
    path: Path,
    pixels: NDArray[Any],
    *,
    photometric: str = "MONOCHROME2",
    sop_class: str | None = None,
    signed: bool = False,
    **attrs: Any,
) -> Path:
    frames = pixels.shape[0] if pixels.ndim == 3 else 1
    bits = 8 if pixels.dtype.itemsize == 1 else 16
    ds = base_dataset(sop_class or (SC if frames == 1 else MF_GRAY_WORD), **attrs)
    ds.Rows, ds.Columns = pixels.shape[-2], pixels.shape[-1]
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = photometric
    ds.BitsAllocated = bits
    ds.BitsStored = attrs.get("BitsStored", bits)
    ds.HighBit = ds.BitsStored - 1
    ds.PixelRepresentation = 1 if signed else 0
    if frames > 1:
        ds.NumberOfFrames = frames
    ds.PixelData = np.ascontiguousarray(pixels).tobytes()
    return save(ds, path)


def rgb(path: Path, pixels: NDArray[np.uint8], *, planar: int = 0, **attrs: Any) -> Path:
    ds = base_dataset(attrs.pop("sop_class", OP8), **attrs)
    ds.Rows, ds.Columns = pixels.shape[0], pixels.shape[1]
    ds.SamplesPerPixel = 3
    ds.PhotometricInterpretation = "RGB"
    ds.PlanarConfiguration = planar
    ds.BitsAllocated = ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    data = pixels.transpose(2, 0, 1) if planar == 1 else pixels
    ds.PixelData = np.ascontiguousarray(data).tobytes()
    return save(ds, path)


def jpeg_baseline_rgb(path: Path, pixels: NDArray[np.uint8]) -> Path:
    buffer = io.BytesIO()
    Image.fromarray(pixels, mode="RGB").save(buffer, format="JPEG", quality=95)
    ds = base_dataset(OP8)
    ds.Rows, ds.Columns = pixels.shape[0], pixels.shape[1]
    ds.SamplesPerPixel = 3
    ds.PhotometricInterpretation = "YBR_FULL_422"
    ds.PlanarConfiguration = 0
    ds.BitsAllocated = ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    ds.PixelData = encapsulate([buffer.getvalue()])
    ds["PixelData"].VR = "OB"
    return save(ds, path, JPEGBaseline8Bit)


def declared_jpeg_ls(path: Path) -> Path:
    """A JPEG-LS file (content irrelevant: no decoder is installed for it)."""
    ds = base_dataset(SC)
    ds.Rows = ds.Columns = 8
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    ds.PixelData = encapsulate([b"\xff\xd8\xff\xf7" + b"\x00" * 60])
    ds["PixelData"].VR = "OB"
    return save(ds, path, JPEGLSLossless)


def rle(path: Path, pixels: NDArray[np.uint8]) -> Path:
    from pydicom.pixels.encoders.base import get_encoder  # noqa: F401 - availability

    ds = base_dataset(SC)
    ds.Rows, ds.Columns = pixels.shape
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    ds.PixelData = pixels.tobytes()
    ds.file_meta = FileMetaDataset()
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.compress(RLELossless, encoding_plugin="pydicom")
    return save(ds, path, RLELossless)


def pdf(path: Path) -> Path:
    ds = base_dataset(PDF, Modality="DOC")
    ds.MIMETypeOfEncapsulatedDocument = "application/pdf"
    ds.EncapsulatedDocument = b"%PDF-1.4 synthetic"
    return save(ds, path)
