"""ocular-imaging pipeline (pure): classification, DICOM display transforms, WebP
derivatives, multiframe strategy. Pixel values are controlled so each transform is
checked numerically on the PREVIEW (decoded back from WebP)."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import pydicom
import pytest
from PIL import Image

from app.imaging.classifier import classify
from app.imaging.pipeline import ImagingPipeline, RenderSettings
from app.imaging.render import apply_window
from app.imaging.vocabulary import Classification, DerivativeType, ProcessingStatus
from tests import imaging_fixtures as fx

PIPE = ImagingPipeline(RenderSettings(preview_quality=100, thumbnail_quality=100))


def preview(result) -> np.ndarray:  # type: ignore[no-untyped-def]
    art = next(a for a in result.artifacts if a.derivative_type is DerivativeType.PREVIEW)
    return np.asarray(Image.open(io.BytesIO(art.data)).convert("L"), dtype=np.int16)


def ramp(width: int = 64, height: int = 32, dtype: type = np.uint8, top: int = 255) -> np.ndarray:
    row = np.linspace(0, top, width).round().astype(dtype)
    return np.tile(row, (height, 1))


# ------------------------------------------------------------ grayscale


def test_monochrome2_8bit_is_identity(tmp_path: Path) -> None:
    pixels = ramp()
    r = PIPE.process(fx.grayscale(tmp_path / "m2.dcm", pixels))
    assert r.status is ProcessingStatus.READY and r.classification is not None
    assert r.classification.kind is Classification.RENDERABLE_2D
    out = preview(r)
    assert np.abs(out - pixels.astype(np.int16)).max() <= 3  # lossy WebP tolerance
    assert r.artifacts[0].params["voi"]["strategy"] == "identity_8bit"


def test_monochrome1_is_inverted(tmp_path: Path) -> None:
    pixels = ramp()
    out = preview(
        PIPE.process(fx.grayscale(tmp_path / "m1.dcm", pixels, photometric="MONOCHROME1"))
    )
    assert out[:, 0].mean() > 250 and out[:, -1].mean() < 5  # 0 → white, 255 → black


def test_window_center_width_is_applied(tmp_path: Path) -> None:
    pixels = np.tile(np.array([0, 1000, 1500, 2000, 4000], dtype=np.uint16).repeat(16), (16, 1))
    path = fx.grayscale(
        tmp_path / "w.dcm", pixels, WindowCenter=1500, WindowWidth=1000, BitsStored=12
    )
    r = PIPE.process(path)
    out = preview(r)
    col = [out[:, i * 16 + 8].mean() for i in range(5)]
    assert col[0] < 3 and col[1] < 3  # below the window → black
    assert abs(col[2] - 128) <= 4  # center → mid gray
    assert col[3] > 252 and col[4] > 252  # above → white
    assert r.artifacts[0].params["voi"] == {
        "strategy": "window",
        "center": 1500.0,
        "width": 1000.0,
        "function": "LINEAR",
    }
    assert r.status is ProcessingStatus.READY


def test_rescale_slope_intercept_before_window(tmp_path: Path) -> None:
    # stored 0..200 with slope 10, intercept -1000 → -1000..1000; window centered at 0
    pixels = np.tile(np.array([0, 100, 200], dtype=np.uint16).repeat(20), (10, 1))
    path = fx.grayscale(
        tmp_path / "r.dcm",
        pixels,
        RescaleSlope=10,
        RescaleIntercept=-1000,
        WindowCenter=0,
        WindowWidth=2000,
    )
    r = PIPE.process(path)
    out = preview(r)
    assert out[:, 10].mean() < 3 and abs(out[:, 30].mean() - 128) <= 4 and out[:, 50].mean() > 252
    assert r.artifacts[0].params["rescale"] == {"slope": 10.0, "intercept": -1000.0}


def test_16bit_without_voi_uses_data_range_and_warns(tmp_path: Path) -> None:
    pixels = ramp(dtype=np.uint16, top=3000)
    r = PIPE.process(fx.grayscale(tmp_path / "nv.dcm", pixels, BitsStored=12))
    assert r.status is ProcessingStatus.WARNING
    assert r.warnings == ["VOI_NOT_SPECIFIED_DATA_RANGE_USED"]
    out = preview(r)
    assert out[:, 0].mean() < 3 and out[:, -1].mean() > 252


def test_voi_lut_function_sigmoid_and_linear_exact() -> None:
    values = np.array([0.0, 50.0, 100.0])
    sig = apply_window(values, 50, 100, "SIGMOID")
    assert sig[1] == pytest.approx(127.5) and sig[0] < sig[1] < sig[2]
    exact = apply_window(values, 50, 100, "LINEAR_EXACT")
    assert exact.tolist() == pytest.approx([0.0, 127.5, 255.0])


# ------------------------------------------------------------ color


@pytest.mark.parametrize("planar", [0, 1])
def test_rgb_including_planar_configuration(tmp_path: Path, planar: int) -> None:
    pixels = np.zeros((20, 30, 3), dtype=np.uint8)
    pixels[:, :10] = (255, 0, 0)
    pixels[:, 10:20] = (0, 255, 0)
    pixels[:, 20:] = (0, 0, 255)
    r = PIPE.process(fx.rgb(tmp_path / f"rgb{planar}.dcm", pixels, planar=planar))
    assert r.status is ProcessingStatus.READY
    art = next(a for a in r.artifacts if a.derivative_type is DerivativeType.PREVIEW)
    out = np.asarray(Image.open(io.BytesIO(art.data)).convert("RGB"), dtype=np.int16)
    assert (out[10, 5] - [255, 0, 0]).__abs__().max() < 20
    assert (out[10, 15] - [0, 255, 0]).__abs__().max() < 20
    assert (out[10, 25] - [0, 0, 255]).__abs__().max() < 20


def test_jpeg_baseline_ybr_is_decoded_to_rgb(tmp_path: Path) -> None:
    pixels = np.zeros((32, 32, 3), dtype=np.uint8)
    pixels[:, :16] = (200, 30, 30)
    pixels[:, 16:] = (30, 30, 200)
    r = PIPE.process(fx.jpeg_baseline_rgb(tmp_path / "j.dcm", pixels))
    assert r.status is ProcessingStatus.READY
    art = next(a for a in r.artifacts if a.derivative_type is DerivativeType.PREVIEW)
    out = np.asarray(Image.open(io.BytesIO(art.data)).convert("RGB"), dtype=np.int16)
    assert out[16, 4][0] > 150 and out[16, 4][2] < 80  # red stays red (YBR → RGB)
    assert out[16, 28][2] > 150 and out[16, 28][0] < 80


def test_rle_lossless_is_supported(tmp_path: Path) -> None:
    r = PIPE.process(fx.rle(tmp_path / "rle.dcm", ramp()))
    assert r.status is ProcessingStatus.READY


# ------------------------------------------------------------ sizes


def test_aspect_ratio_preserved_and_no_upscale(tmp_path: Path) -> None:
    big = PIPE.process(fx.grayscale(tmp_path / "big.dcm", ramp(width=2000, height=1000)))
    sizes = {a.derivative_type: (a.width, a.height) for a in big.artifacts}
    assert sizes[DerivativeType.THUMBNAIL] == (256, 128)
    assert sizes[DerivativeType.PREVIEW] == (1024, 512)
    small = PIPE.process(fx.grayscale(tmp_path / "small.dcm", ramp(width=100, height=40)))
    sizes = {a.derivative_type: (a.width, a.height) for a in small.artifacts}
    assert sizes[DerivativeType.PREVIEW] == (100, 40)  # never upscaled
    assert sizes[DerivativeType.THUMBNAIL] == (100, 40)


def test_derivatives_are_webp_with_their_own_sha256(tmp_path: Path) -> None:
    source = fx.grayscale(tmp_path / "s.dcm", ramp())
    before = source.read_bytes()
    r = PIPE.process(source)
    assert source.read_bytes() == before  # the original is only read
    for art in r.artifacts:
        assert (
            art.mime_type == "image/webp" and art.data[:4] == b"RIFF" and art.data[8:12] == b"WEBP"
        )
        assert art.sha256 == hashlib.sha256(art.data).hexdigest()
    again = PIPE.process(source)
    assert [a.sha256 for a in again.artifacts] == [a.sha256 for a in r.artifacts]  # deterministic


# ------------------------------------------------------------ multiframe


def test_multiframe_uses_middle_frame_and_builds_manifest(tmp_path: Path) -> None:
    frames = np.stack([np.full((16, 16), 20 * n, dtype=np.uint8) for n in range(7)])
    r = PIPE.process(fx.grayscale(tmp_path / "mf.dcm", frames, sop_class=fx.MF_GRAY_BYTE))
    assert r.classification is not None and r.classification.kind is Classification.MULTIFRAME
    assert r.frame_manifest == {
        "frame_count": 7,
        "frame_indexes": {"start": 0, "stop": 7},
        "representative_frame_index": 3,
        "strategy": "middle_frame",
        "strategy_note": "technical visualization; not a clinical summary of the exam",
        "pipeline_version": 1,
    }
    assert {a.frame_index for a in r.artifacts} == {3}
    assert abs(preview(r).mean() - 60) <= 2  # frame 3 was rendered (value 60), not frame 0


# ------------------------------------------------------------ not renderable


def test_unsupported_sop_class(tmp_path: Path) -> None:
    ds_path = fx.grayscale(tmp_path / "u.dcm", ramp(), sop_class="1.2.840.10008.5.1.4.1.1.481.2")
    r = PIPE.process(ds_path)  # RT Dose: pixels exist but are not an image to display
    assert r.status is ProcessingStatus.UNSUPPORTED and r.error_code == "SOP_CLASS_NOT_SUPPORTED"
    assert r.artifacts == []


def test_missing_pixel_data(tmp_path: Path) -> None:
    path = fx.save(fx.base_dataset(fx.VISUAL_FIELD, Modality="OPV"), tmp_path / "vf.dcm")
    r = PIPE.process(path)
    assert r.status is ProcessingStatus.UNSUPPORTED and r.error_code == "NO_PIXEL_DATA"


def test_document_is_classified_not_rendered(tmp_path: Path) -> None:
    r = PIPE.process(fx.pdf(tmp_path / "doc.dcm"))
    assert r.classification is not None and r.classification.kind is Classification.DOCUMENT
    assert r.status is ProcessingStatus.UNSUPPORTED and r.artifacts == []


def test_transfer_syntax_without_decoder_is_unsupported(tmp_path: Path) -> None:
    r = PIPE.process(fx.declared_jpeg_ls(tmp_path / "jls.dcm"))
    assert r.error_code == "TRANSFER_SYNTAX_NOT_DECODABLE" and r.artifacts == []


def test_palette_color_is_unsupported(tmp_path: Path) -> None:
    r = PIPE.process(fx.grayscale(tmp_path / "p.dcm", ramp(), photometric="PALETTE COLOR"))
    assert r.error_code == "PHOTOMETRIC_NOT_SUPPORTED"


def test_corrupt_pixel_data_fails_without_inventing_pixels(tmp_path: Path) -> None:
    path = fx.grayscale(tmp_path / "c.dcm", ramp())
    ds = pydicom.dcmread(path)
    ds.PixelData = ds.PixelData[:100]  # truncated
    ds.save_as(path)
    r = PIPE.process(path)
    assert r.status is ProcessingStatus.FAILED and r.error_code == "DECODE_FAILED"
    assert r.artifacts == []


def test_not_dicom(tmp_path: Path) -> None:
    junk = tmp_path / "x.dcm"
    junk.write_bytes(b"nope")
    assert PIPE.process(junk).error_code == "NOT_DICOM"


def test_classification_reads_required_attributes(tmp_path: Path) -> None:
    ds = pydicom.dcmread(fx.grayscale(tmp_path / "a.dcm", ramp()))
    c = classify(ds)
    assert (c.rows, c.columns, c.bits_allocated, c.samples_per_pixel) == (32, 64, 8, 1)
    assert c.photometric_interpretation == "MONOCHROME2" and c.has_pixel_data


def test_voi_lut_sequence_is_applied(tmp_path: Path) -> None:
    from pydicom.dataset import Dataset

    pixels = np.tile(np.array([0, 1, 2, 3], dtype=np.uint16).repeat(8), (8, 1))
    lut = Dataset()
    lut.add_new(0x00283002, "US", [4, 0, 8])  # 4 entries, first mapped value 0, 8-bit output
    lut.add_new(0x00283006, "US", [255, 0, 128, 64])  # deliberately non-monotonic
    path = fx.grayscale(tmp_path / "voi.dcm", pixels, BitsStored=12, VOILUTSequence=[lut])
    r = PIPE.process(path)
    out = preview(r)
    measured = [out[:, i * 8 + 4].mean() for i in range(4)]
    for got, expected in zip(measured, [255, 0, 128, 64], strict=True):
        assert abs(got - expected) <= 4
    assert r.artifacts[0].params["voi"] == {"strategy": "voi_lut_sequence"}
