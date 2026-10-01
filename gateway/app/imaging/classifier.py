"""Classify an instance BEFORE touching pixels.

    DOCUMENT       Encapsulated PDF/CDA, Structured Reports — never rendered as an image
    UNSUPPORTED    anything this pipeline cannot render faithfully (reason code below)
    MULTIFRAME     renderable, NumberOfFrames > 1
    RENDERABLE_2D  renderable single frame

Conservative by design: an explicit allowlist of image SOP Classes, photometric
interpretations, bit depths and transfer syntaxes whose decoder is installed.
Unknown → UNSUPPORTED (never a wrong image). See docs/DICOM_RENDERING_SUPPORT.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydicom.dataset import Dataset
from pydicom.pixels.decoders.base import get_decoder
from pydicom.uid import UID

from app.imaging.vocabulary import Classification

_SOP = "1.2.840.10008.5.1.4.1.1."
RENDERABLE_SOP_CLASSES: dict[str, str] = {
    _SOP + "77.1.5.1": "Ophthalmic Photography 8 Bit Image",
    _SOP + "77.1.5.2": "Ophthalmic Photography 16 Bit Image",
    _SOP + "77.1.5.4": "Ophthalmic Tomography Image",
    _SOP + "77.1.5.5": "Wide Field Ophthalmic Photography Stereographic Projection Image",
    _SOP + "77.1.5.7": "Ophthalmic OCT En Face Image",
    _SOP + "77.1.4": "VL Photographic Image",
    _SOP + "7": "Secondary Capture Image",
    _SOP + "7.2": "Multi-frame Grayscale Byte Secondary Capture Image",
    _SOP + "7.3": "Multi-frame Grayscale Word Secondary Capture Image",
    _SOP + "7.4": "Multi-frame True Color Secondary Capture Image",
    _SOP + "1": "Computed Radiography Image",
    _SOP + "1.1": "Digital X-Ray Image - For Presentation",
    _SOP + "2": "CT Image",
    _SOP + "4": "MR Image",
}
DOCUMENT_SOP_PREFIXES = (_SOP + "104.", _SOP + "88.")  # Encapsulated docs, Structured Reports
GRAYSCALE = {"MONOCHROME1", "MONOCHROME2"}
COLOR = {"RGB", "YBR_FULL", "YBR_FULL_422"}


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    kind: Classification
    reason_code: str | None
    sop_class_uid: str | None
    transfer_syntax_uid: str | None
    photometric_interpretation: str | None
    samples_per_pixel: int | None
    bits_allocated: int | None
    bits_stored: int | None
    rows: int | None
    columns: int | None
    number_of_frames: int
    has_pixel_data: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "classification": self.kind.value,
            "reason_code": self.reason_code,
            "sop_class_uid": self.sop_class_uid,
            "transfer_syntax_uid": self.transfer_syntax_uid,
            "photometric_interpretation": self.photometric_interpretation,
            "samples_per_pixel": self.samples_per_pixel,
            "bits_allocated": self.bits_allocated,
            "bits_stored": self.bits_stored,
            "rows": self.rows,
            "columns": self.columns,
            "number_of_frames": self.number_of_frames,
        }


def _int(ds: Dataset, keyword: str) -> int | None:
    try:
        value = ds.get(keyword)
        return None if value in (None, "") else int(value)
    except (TypeError, ValueError):
        return None


def decoder_available(transfer_syntax_uid: str | None) -> bool:
    if not transfer_syntax_uid:
        return False
    try:
        return bool(get_decoder(UID(transfer_syntax_uid)).is_available)
    except (NotImplementedError, ValueError, KeyError):
        return False


def classify(ds: Dataset) -> ClassificationResult:
    sop = str(ds.get("SOPClassUID", "") or "") or None
    meta = getattr(ds, "file_meta", None)
    ts = str(meta.TransferSyntaxUID) if meta is not None and "TransferSyntaxUID" in meta else None
    pi = str(ds.get("PhotometricInterpretation", "") or "").strip().upper() or None
    frames = _int(ds, "NumberOfFrames") or 1
    has_pixels = "PixelData" in ds
    base: dict[str, Any] = {
        "sop_class_uid": sop,
        "transfer_syntax_uid": ts,
        "photometric_interpretation": pi,
        "samples_per_pixel": _int(ds, "SamplesPerPixel"),
        "bits_allocated": _int(ds, "BitsAllocated"),
        "bits_stored": _int(ds, "BitsStored"),
        "rows": _int(ds, "Rows"),
        "columns": _int(ds, "Columns"),
        "number_of_frames": frames,
        "has_pixel_data": has_pixels,
    }

    def result(kind: Classification, reason: str | None = None) -> ClassificationResult:
        return ClassificationResult(kind=kind, reason_code=reason, **base)

    if sop and sop.startswith(DOCUMENT_SOP_PREFIXES):
        return result(Classification.DOCUMENT, "DOCUMENT_NOT_RENDERED")
    if not has_pixels:
        if "FloatPixelData" in ds or "DoubleFloatPixelData" in ds:
            return result(Classification.UNSUPPORTED, "FLOAT_PIXEL_DATA_NOT_SUPPORTED")
        return result(Classification.UNSUPPORTED, "NO_PIXEL_DATA")
    if sop not in RENDERABLE_SOP_CLASSES:
        return result(Classification.UNSUPPORTED, "SOP_CLASS_NOT_SUPPORTED")
    if not base["rows"] or not base["columns"]:
        return result(Classification.UNSUPPORTED, "IMAGE_DIMENSIONS_INVALID")
    samples, bits = base["samples_per_pixel"], base["bits_allocated"]
    if pi in GRAYSCALE:
        if samples != 1 or bits not in (8, 16):
            return result(Classification.UNSUPPORTED, "PIXEL_FORMAT_NOT_SUPPORTED")
    elif pi in COLOR:
        if samples != 3 or bits != 8:
            return result(Classification.UNSUPPORTED, "PIXEL_FORMAT_NOT_SUPPORTED")
    else:
        return result(Classification.UNSUPPORTED, "PHOTOMETRIC_NOT_SUPPORTED")
    if not decoder_available(ts):
        return result(Classification.UNSUPPORTED, "TRANSFER_SYNTAX_NOT_DECODABLE")
    if frames > 1:
        return result(Classification.MULTIFRAME)
    return result(Classification.RENDERABLE_2D)
