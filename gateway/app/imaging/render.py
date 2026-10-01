"""Display rendering of ONE frame (visualization only — never diagnostic output).

Grayscale (MONOCHROME1/2), in DICOM order (PS3.3 C.11):
  1. stored values → Modality LUT: RescaleSlope/RescaleIntercept (top level or the
     frame's Pixel Value Transformation functional group) or Modality LUT Sequence
  2. VOI: WindowCenter/WindowWidth (first pair; top level or Frame VOI LUT functional
     group) with VOILUTFunction LINEAR / LINEAR_EXACT / SIGMOID, or a VOI LUT Sequence
     2b. no VOI in the object: 8-bit data without rescale → identity; otherwise the
         frame's actual data range (strategy "data_range", reported as a WARNING)
  3. MONOCHROME1 → inverted (0 = white)
Color (RGB, YBR_FULL, YBR_FULL_422; 8 bit): pydicom decodes (PlanarConfiguration
handled) and converts YBR → RGB; values are not windowed.

Output is an 8-bit PIL image. Non-square pixels (PixelAspectRatio) are NOT
corrected and are reported. Nothing here writes to the original.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image
from pydicom.dataset import Dataset
from pydicom.pixels.processing import apply_modality_lut, apply_voi
from pydicom.pixels.utils import pixel_array

Float = NDArray[np.float64]


class RenderError(Exception):
    """Deterministic rendering failure. `code` is technical (no values, no PHI)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class RenderedFrame:
    image: Image.Image
    params: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _functional_group(ds: Dataset, frame: int, sequence: str) -> Any:
    """First item of a functional-group macro for this frame (per-frame wins over shared)."""
    per_frame = ds.get("PerFrameFunctionalGroupsSequence")
    if per_frame and len(per_frame) > frame and per_frame[frame].get(sequence):
        return per_frame[frame].get(sequence)[0]
    shared = ds.get("SharedFunctionalGroupsSequence")
    if shared and shared[0].get(sequence):
        return shared[0].get(sequence)[0]
    return None


def _first(value: Any) -> float:
    if hasattr(value, "__iter__") and not isinstance(value, str | bytes):
        value = next(iter(value))
    return float(value)


def _window(ds: Dataset, frame: int) -> tuple[float, float, str] | None:
    source: Any = ds if "WindowCenter" in ds and "WindowWidth" in ds else None
    if source is None:
        item = _functional_group(ds, frame, "FrameVOILUTSequence")
        if item is not None and "WindowCenter" in item and "WindowWidth" in item:
            source = item
    if source is None:
        return None
    function = str(source.get("VOILUTFunction", "LINEAR") or "LINEAR").upper()
    return _first(source.WindowCenter), _first(source.WindowWidth), function


def _rescale(ds: Dataset, frame: int) -> tuple[float, float] | None:
    source: Any = ds if "RescaleSlope" in ds or "RescaleIntercept" in ds else None
    if source is None:
        item = _functional_group(ds, frame, "PixelValueTransformationSequence")
        if item is not None and ("RescaleSlope" in item or "RescaleIntercept" in item):
            source = item
    if source is None:
        return None
    return float(source.get("RescaleSlope", 1) or 1), float(source.get("RescaleIntercept", 0) or 0)


def apply_window(values: Float, center: float, width: float, function: str) -> Float:
    """DICOM VOI functions (PS3.3 C.11.2.1.2/3) mapped to [0, 255]."""
    if function == "SIGMOID":
        if width <= 0:
            raise RenderError("WINDOW_WIDTH_INVALID")
        return 255.0 / (1.0 + np.exp(-4.0 * (values - center) / width))
    if function == "LINEAR_EXACT":
        if width <= 0:
            raise RenderError("WINDOW_WIDTH_INVALID")
        out = (values - center) / width + 0.5
    elif function == "LINEAR":
        if width < 1:
            raise RenderError("WINDOW_WIDTH_INVALID")
        out = (values - (center - 0.5)) / (width - 1) + 0.5
    else:
        raise RenderError("VOI_LUT_FUNCTION_NOT_SUPPORTED")
    return np.clip(out, 0.0, 1.0) * 255.0


def _to_uint8(values: Float) -> NDArray[np.uint8]:
    return np.clip(np.rint(values), 0, 255).astype(np.uint8)


def render_grayscale(ds: Dataset, raw: NDArray[Any], frame: int) -> RenderedFrame:
    params: dict[str, Any] = {"photometric_interpretation": str(ds.PhotometricInterpretation)}
    warnings: list[str] = []
    values: Float
    rescaled = False
    if "ModalityLUTSequence" in ds:
        values = np.asarray(apply_modality_lut(raw, ds), dtype=np.float64)
        params["modality_lut"] = "sequence"
        rescaled = True
    else:
        values = raw.astype(np.float64)
        rescale = _rescale(ds, frame)
        if rescale is not None and rescale != (1.0, 0.0):
            slope, intercept = rescale
            values = values * slope + intercept
            params["rescale"] = {"slope": slope, "intercept": intercept}
            rescaled = True

    window = _window(ds, frame)
    if window is not None:
        center, width, function = window
        out = apply_window(values, center, width, function)
        params["voi"] = {
            "strategy": "window",
            "center": center,
            "width": width,
            "function": function,
        }
    elif "VOILUTSequence" in ds:
        source = np.rint(values).astype(np.int64) if rescaled else raw
        lut_values = np.asarray(apply_voi(source, ds, index=0), dtype=np.float64)
        bits = int(ds.VOILUTSequence[0].LUTDescriptor[2])
        out = lut_values / float(2**bits - 1) * 255.0
        params["voi"] = {"strategy": "voi_lut_sequence"}
    elif int(ds.BitsAllocated) == 8 and not rescaled and int(ds.get("PixelRepresentation", 0)) == 0:
        out = values
        params["voi"] = {"strategy": "identity_8bit"}
    else:
        low, high = float(np.min(values)), float(np.max(values))
        out = (
            np.zeros_like(values)
            if math.isclose(low, high)
            else (values - low) / (high - low) * 255.0
        )
        params["voi"] = {"strategy": "data_range", "min": low, "max": high}
        warnings.append("VOI_NOT_SPECIFIED_DATA_RANGE_USED")

    if str(ds.PhotometricInterpretation).upper() == "MONOCHROME1":
        out = 255.0 - out
        params["inverted"] = True
    return RenderedFrame(Image.fromarray(_to_uint8(out), mode="L"), params, warnings)


def render_frame(path: Path, ds: Dataset, frame: int) -> RenderedFrame:
    """Decode exactly one frame from the file and render it for display."""
    try:
        raw = pixel_array(str(path), index=frame)  # decodes only this frame; YBR → RGB
    except Exception as exc:  # codec errors are not typed consistently across plugins
        raise RenderError("DECODE_FAILED") from exc
    pi = str(ds.PhotometricInterpretation).upper()
    if pi in {"MONOCHROME1", "MONOCHROME2"}:
        if raw.ndim != 2:
            raise RenderError("UNEXPECTED_PIXEL_SHAPE")
        rendered = render_grayscale(ds, raw, frame)
    else:
        if raw.ndim != 3 or raw.shape[-1] != 3 or raw.dtype != np.uint8:
            raise RenderError("UNEXPECTED_PIXEL_SHAPE")
        rendered = RenderedFrame(
            Image.fromarray(raw, mode="RGB"), {"photometric_interpretation": pi, "color": "RGB"}
        )
    aspect = ds.get("PixelAspectRatio")
    if aspect is not None and len(aspect) == 2 and int(aspect[0]) != int(aspect[1]):
        rendered.warnings.append("NON_SQUARE_PIXELS_NOT_CORRECTED")
    rendered.params["frame_index"] = frame
    return rendered
