"""Conservative normalizations: clinical modality, laterality, processing status."""

from __future__ import annotations

import pytest

from app.imaging.vocabulary import (
    ClinicalModality as M,
)
from app.imaging.vocabulary import (
    Laterality as L,
)
from app.imaging.vocabulary import (
    ProcessingStatus as S,
)
from app.imaging.vocabulary import (
    aggregate_status,
    instance_processing_status,
    normalize_clinical_modality,
    normalize_laterality,
)

SOP = "1.2.840.10008.5.1.4.1.1."


@pytest.mark.parametrize(
    ("modality", "sop", "expected"),
    [
        ("OPT", None, M.OCT),
        (None, SOP + "77.1.5.4", M.OCT),
        ("OT", SOP + "77.1.5.8", M.OCT),  # SOP Class wins over a generic Modality
        ("OP", None, M.FUNDUS),
        (None, SOP + "77.1.5.1", M.FUNDUS),
        ("OPV", None, M.VISUAL_FIELD),
        (None, SOP + "80.1", M.VISUAL_FIELD),
        (None, SOP + "82.1", M.TOPOGRAPHY),
        ("OAM", None, M.BIOMETRY),
        (None, SOP + "78.8", M.BIOMETRY),
        ("DOC", None, M.DOCUMENT),
        (None, SOP + "104.1", M.DOCUMENT),
        ("OT", SOP + "7", M.UNKNOWN),  # secondary capture: could be anything
        ("CT", None, M.UNKNOWN),
        (None, None, M.UNKNOWN),
        ("opt ", None, M.OCT),
    ],
)
def test_clinical_modality(modality: str | None, sop: str | None, expected: M) -> None:
    assert normalize_clinical_modality(modality, sop) is expected


def test_tomography_and_angiography_are_never_guessed() -> None:
    produced = {
        normalize_clinical_modality(m, None)
        for m in ("OP", "OPT", "OPV", "OAM", "XA", "OT", "IVOCT", "SC")
    }
    assert M.TOMOGRAPHY not in produced and M.ANGIOGRAPHY not in produced


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (("R",), L.OD),
        (("L",), L.OS),
        (("B",), L.OU),
        (("U",), L.UNKNOWN),
        ((None, "L"), L.OS),
        (("", "R"), L.OD),
        ((None, None), L.UNKNOWN),
        (("r",), L.OD),
        (("OD",), L.UNKNOWN),  # not a DICOM laterality code: never interpreted
    ],
)
def test_laterality(values: tuple[str | None, ...], expected: L) -> None:
    assert normalize_laterality(*values) is expected


def test_instance_status_mapping() -> None:
    assert instance_processing_status("pending", None) is S.RECEIVED
    assert instance_processing_status("stored", None) is S.STORED
    assert instance_processing_status(None, None) is S.STORED  # legacy frontend row
    assert instance_processing_status("stored", "PROCESSING") is S.PROCESSING
    for value in ("READY", "WARNING", "FAILED", "UNSUPPORTED"):
        assert instance_processing_status("stored", value) is S(value)


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ([], None),
        ([S.READY, S.READY], S.READY),
        ([S.READY, S.PROCESSING], S.PROCESSING),
        ([S.READY, S.STORED], S.PROCESSING),
        ([S.READY, S.UNSUPPORTED], S.WARNING),
        ([S.WARNING], S.WARNING),
        ([S.FAILED, S.UNSUPPORTED], S.FAILED),
        ([S.UNSUPPORTED], S.UNSUPPORTED),
    ],
)
def test_aggregate_status(statuses: list[S], expected: S | None) -> None:
    assert aggregate_status(statuses) == expected
