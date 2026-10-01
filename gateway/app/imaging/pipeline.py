"""ocular-imaging pipeline: original DICOM file → classification + display derivatives.

Pure function of (original bytes, pipeline version, renderer version, settings):
no database, no object storage, no network. The worker service persists what
this returns. The original file is only read.

v1 materializes THUMBNAIL and PREVIEW (WebP) of ONE frame:
  * RENDERABLE_2D → frame 0
  * MULTIFRAME    → representative frame = floor(frame_count / 2) ("middle_frame",
                    a TECHNICAL visualization choice — it does not summarize the exam
                    clinically) + a FrameManifest (no frame is extracted in advance)
  * DOCUMENT / UNSUPPORTED → no derivative, explicit reason code
Derivatives are for visualization only; they never replace the original for
diagnostic interpretation.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pydicom
from PIL import Image
from pydicom.errors import InvalidDicomError

from app.imaging.classifier import ClassificationResult, classify
from app.imaging.render import RenderError, render_frame
from app.imaging.vocabulary import (
    PIPELINE_NAME,
    PIPELINE_VERSION,
    RENDERER_VERSION,
    Classification,
    DerivativeType,
    ProcessingStatus,
)

WEBP = "image/webp"
FRAME_STRATEGY = "middle_frame"


@dataclass(frozen=True, slots=True)
class RenderSettings:
    thumbnail_max_dimension: int = 256
    preview_max_dimension: int = 1024
    thumbnail_quality: int = 80
    preview_quality: int = 90


@dataclass(frozen=True, slots=True)
class DerivativeArtifact:
    derivative_type: DerivativeType
    frame_index: int | None
    data: bytes
    mime_type: str
    width: int
    height: int
    sha256: str
    params: dict[str, Any]

    @property
    def file_name(self) -> str:
        suffix = f"-f{self.frame_index}" if self.frame_index is not None else ""
        return f"{self.derivative_type.value.lower()}{suffix}.webp"


@dataclass
class PipelineResult:
    status: ProcessingStatus
    classification: ClassificationResult | None
    error_code: str | None = None
    warnings: list[str] = field(default_factory=list)
    artifacts: list[DerivativeArtifact] = field(default_factory=list)
    frame_manifest: dict[str, Any] | None = None
    imaging_metadata: dict[str, Any] = field(default_factory=dict)

    def processing_metadata(self) -> dict[str, Any]:
        return {
            "classification": self.classification.to_dict() if self.classification else None,
            "warnings": self.warnings,
            "frame_manifest": self.frame_manifest,
            "imaging": self.imaging_metadata,
        }


def _text(ds: pydicom.Dataset, keyword: str) -> str | None:
    value = ds.get(keyword)
    return str(value).strip() or None if value is not None else None


def ophthalmic_metadata(ds: pydicom.Dataset) -> dict[str, Any]:
    """Technical/device metadata kept for later analysis (no patient data)."""
    return {
        key: _text(ds, keyword)
        for key, keyword in (
            ("modality", "Modality"),
            ("laterality", "Laterality"),
            ("image_laterality", "ImageLaterality"),
            ("sop_class_uid", "SOPClassUID"),
            ("manufacturer", "Manufacturer"),
            ("manufacturer_model_name", "ManufacturerModelName"),
            ("device_serial_number", "DeviceSerialNumber"),
            ("station_name", "StationName"),
            ("photometric_interpretation", "PhotometricInterpretation"),
        )
    } | {
        "rows": int(ds.Rows) if "Rows" in ds else None,
        "columns": int(ds.Columns) if "Columns" in ds else None,
        "number_of_frames": int(ds.get("NumberOfFrames", 1) or 1),
    }


def encode_webp(image: Image.Image, max_dimension: int, quality: int) -> tuple[bytes, int, int]:
    """Aspect ratio preserved, never upscaled (Image.thumbnail only shrinks)."""
    resized = image.copy()
    resized.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
    if resized.mode != "RGB":
        resized = resized.convert("RGB")
    buffer = io.BytesIO()
    resized.save(buffer, format="WEBP", quality=quality, method=4, exact=True)
    return buffer.getvalue(), resized.width, resized.height


class ImagingPipeline:
    def __init__(
        self,
        settings: RenderSettings | None = None,
        *,
        name: str = PIPELINE_NAME,
        version: int = PIPELINE_VERSION,
        renderer_version: int = RENDERER_VERSION,
    ) -> None:
        self.settings = settings or RenderSettings()
        self.name = name
        self.version = version
        self.renderer_version = renderer_version

    @property
    def folder(self) -> str:
        return f"{self.name}-p{self.version}-r{self.renderer_version}"

    def process(self, path: Path) -> PipelineResult:
        try:
            ds = pydicom.dcmread(str(path), defer_size="1 MB")
        except InvalidDicomError:
            return PipelineResult(ProcessingStatus.FAILED, None, "NOT_DICOM")
        except Exception:
            return PipelineResult(ProcessingStatus.FAILED, None, "DICOM_UNPARSABLE")

        classification = classify(ds)
        result = PipelineResult(
            ProcessingStatus.PROCESSING, classification, imaging_metadata=ophthalmic_metadata(ds)
        )
        if classification.kind in (Classification.DOCUMENT, Classification.UNSUPPORTED):
            result.status = ProcessingStatus.UNSUPPORTED
            result.error_code = classification.reason_code
            return result

        frame_count = classification.number_of_frames
        frame = 0
        if classification.kind is Classification.MULTIFRAME:
            frame = frame_count // 2
            result.frame_manifest = {
                "frame_count": frame_count,
                "frame_indexes": {"start": 0, "stop": frame_count},  # [start, stop)
                "representative_frame_index": frame,
                "strategy": FRAME_STRATEGY,
                "strategy_note": "technical visualization; not a clinical summary of the exam",
                "pipeline_version": self.version,
            }
        try:
            rendered = render_frame(path, ds, frame)
        except RenderError as exc:
            result.status = ProcessingStatus.FAILED
            result.error_code = exc.code
            return result

        frame_index = frame if classification.kind is Classification.MULTIFRAME else None
        for derivative_type, max_dim, quality in (
            (
                DerivativeType.THUMBNAIL,
                self.settings.thumbnail_max_dimension,
                self.settings.thumbnail_quality,
            ),
            (
                DerivativeType.PREVIEW,
                self.settings.preview_max_dimension,
                self.settings.preview_quality,
            ),
        ):
            data, width, height = encode_webp(rendered.image, max_dim, quality)
            result.artifacts.append(
                DerivativeArtifact(
                    derivative_type=derivative_type,
                    frame_index=frame_index,
                    data=data,
                    mime_type=WEBP,
                    width=width,
                    height=height,
                    sha256=hashlib.sha256(data).hexdigest(),
                    params={
                        **rendered.params,
                        "max_dimension": max_dim,
                        "quality": quality,
                        "format": "webp",
                        "source_size": [rendered.image.width, rendered.image.height],
                    },
                )
            )
        result.warnings = rendered.warnings
        result.status = ProcessingStatus.WARNING if rendered.warnings else ProcessingStatus.READY
        return result
