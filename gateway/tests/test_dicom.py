"""DICOM foundation — synthetic fixtures only (no real patient data)."""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.cli import inspect_dicom
from app.core.logging import JsonFormatter
from app.dicom import (
    DicomError,
    NotDicom,
    UidProblem,
    ValidationStatus,
    check_uid,
    inspect_file,
    read_dicom,
    sha256_file,
)
from app.dicom.metadata import extract_metadata
from app.domain.imaging.records import (
    NotIngestable,
    build_imaging_graph,
    parse_dicom_date,
    to_imaging_instance_row,
    to_imaging_series_row,
    to_imaging_study_row,
)
from app.domain.patients.matching import (
    MatchOutcome,
    PatientCandidate,
    PatientMatchingInput,
    decide_match,
    normalize_name_component,
)
from app.storage import original_object_key
from scripts.synthetic_dicom import (
    SERIES_UID,
    SOP_UID,
    STUDY_UID,
    SYNTHETIC_PATIENT,
    write_synthetic,
)

PHI_VALUES = [v for v in SYNTHETIC_PATIENT.values() if len(v) > 2] + ["SYNTHETIC OCT STUDY"]


def codes(inspection: object) -> set[str]:
    return {i.code for i in inspection.validation.issues}  # type: ignore[attr-defined]


@pytest.fixture
def dcm(tmp_path: Path) -> Path:
    return write_synthetic(tmp_path / "exam.dcm")


# ------------------------------------------------------------ reader / checksum


def test_valid_file_is_read_and_checksummed(dcm: Path) -> None:
    before = dcm.read_bytes()
    before_mtime = dcm.stat().st_mtime_ns
    result = read_dicom(dcm)
    assert result.sha256 == hashlib.sha256(before).hexdigest()
    assert result.size_bytes == len(before)
    # immutable source: bytes and mtime untouched
    assert dcm.read_bytes() == before
    assert dcm.stat().st_mtime_ns == before_mtime
    # pixel data was not loaded
    assert "PixelData" not in result.dataset
    assert "SYNTHETIC" not in repr(result)


def test_checksum_is_deterministic(tmp_path: Path) -> None:
    a = write_synthetic(tmp_path / "a.dcm")
    b = write_synthetic(tmp_path / "b.dcm")
    assert sha256_file(a) == sha256_file(b)
    assert inspect_file(a).sha256 == inspect_file(b).sha256
    c = write_synthetic(tmp_path / "c.dcm", overrides={"InstanceNumber": 2})
    assert sha256_file(c)[0] != sha256_file(a)[0]


def test_file_name_is_not_identity(tmp_path: Path) -> None:
    a = write_synthetic(tmp_path / "SILVA^MARIA-olho-direito.dcm")
    b = write_synthetic(tmp_path / "1.dcm")
    ia, ib = inspect_file(a), inspect_file(b)
    assert ia.metadata is not None and ib.metadata is not None
    assert ia.metadata.identifiers == ib.metadata.identifiers  # identity = UIDs


@pytest.mark.parametrize(
    "content", [b"", b"hello, not dicom", b"\x00" * 128 + b"NOPE" + b"\x00" * 64, b"%PDF-1.7\n"]
)
def test_non_dicom_is_rejected(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "file.dcm"
    path.write_bytes(content)
    with pytest.raises(NotDicom):
        read_dicom(path)
    inspection = inspect_file(path)
    assert inspection.validation.status is ValidationStatus.INVALID
    assert codes(inspection) == {"NOT_DICOM"}
    assert inspection.sha256 == hashlib.sha256(content).hexdigest()


def test_truncated_dicom_is_invalid(dcm: Path, tmp_path: Path) -> None:
    truncated = tmp_path / "t.dcm"
    truncated.write_bytes(dcm.read_bytes()[:200])
    inspection = inspect_file(truncated)
    assert inspection.validation.status is ValidationStatus.INVALID


def test_missing_file_is_unreadable(tmp_path: Path) -> None:
    with pytest.raises(DicomError):
        read_dicom(tmp_path / "missing.dcm")
    assert codes(inspect_file(tmp_path / "missing.dcm")) == {"FILE_UNREADABLE"}


def test_size_limit(dcm: Path) -> None:
    assert codes(inspect_file(dcm, max_bytes=10)) == {"FILE_TOO_LARGE"}


# ------------------------------------------------------------ metadata


def test_metadata_extraction(dcm: Path) -> None:
    md = inspect_file(dcm).metadata
    assert md is not None
    assert md.identifiers.study_instance_uid == STUDY_UID
    assert md.identifiers.series_instance_uid == SERIES_UID
    assert md.identifiers.sop_instance_uid == SOP_UID
    assert md.identifiers.transfer_syntax_uid == "1.2.840.10008.1.2.1"
    assert md.patient.patient_id == "SYN-000123"
    assert md.patient.patient_name == "SYNTHETIC^PATIENT^ALPHA"
    assert md.patient.patient_birth_date == "19580412"
    assert md.patient.accession_number == "SYN-ACC-0001"
    assert md.clinical_text.study_date == "20260929"
    assert md.series.series_number == 1
    assert md.series.modality == "OPT"
    assert md.series.laterality == "R"
    assert md.instance.image_laterality == "R"
    assert md.equipment.manufacturer_model_name == "SYNTH-OCT-1"
    assert md.equipment.software_versions == ["1.0.0", "fw-2.1"]
    assert (md.image.rows, md.image.columns, md.image.bits_stored) == (4, 4, 8)
    assert md.image.number_of_frames is None


def test_multiframe_metadata(tmp_path: Path) -> None:
    md = inspect_file(write_synthetic(tmp_path / "mf.dcm", frames=7)).metadata
    assert md is not None
    assert md.image.number_of_frames == 7
    assert md.identifiers.sop_class_uid == "1.2.840.10008.5.1.4.1.1.77.1.5.4"


def test_missing_optional_metadata_does_not_fail(tmp_path: Path) -> None:
    optional = [
        "PatientName", "PatientBirthDate", "PatientSex", "AccessionNumber", "StudyDescription",
        "SeriesDescription", "Manufacturer", "ManufacturerModelName", "DeviceSerialNumber",
        "StationName", "SoftwareVersions", "Laterality", "ImageLaterality", "SeriesNumber",
        "InstanceNumber", "StudyDate", "StudyTime", "IssuerOfPatientID",
    ]  # fmt: skip
    path = write_synthetic(tmp_path / "x.dcm", overrides=dict.fromkeys(optional))
    inspection = inspect_file(path)
    assert inspection.validation.status is ValidationStatus.VALID
    md = inspection.metadata
    assert md is not None
    assert md.patient.patient_name is None
    assert md.equipment.manufacturer is None
    assert md.series.series_number is None


def test_phi_is_isolated_and_masked(dcm: Path) -> None:
    md = inspect_file(dcm).metadata
    assert md is not None
    safe = json.dumps(md.safe_summary())
    for value in PHI_VALUES:
        assert value not in safe
        assert value not in repr(md)
    assert "SYN-000123" in json.dumps(md.sensitive())
    assert set(md.log_fields("abc")) == {
        "study_instance_uid", "series_instance_uid", "sop_instance_uid", "sop_class_uid",
        "modality", "sha256",
    }  # fmt: skip


# ------------------------------------------------------------ validation


@pytest.mark.parametrize("attribute", ["StudyInstanceUID", "SeriesInstanceUID", "SOPInstanceUID"])
def test_missing_required_uid_is_invalid(tmp_path: Path, attribute: str) -> None:
    path = write_synthetic(tmp_path / "x.dcm", overrides={attribute: None})
    inspection = inspect_file(path)
    assert inspection.validation.status is ValidationStatus.INVALID
    assert any(
        i.code == "UID_MISSING" and i.attribute == attribute for i in inspection.validation.errors
    )


@pytest.mark.parametrize("bad", ["1.2.abc.4", "1..2", "1.2.", ".1.2", "1." + "2" * 70])
def test_malformed_uid_is_invalid_and_not_corrected(tmp_path: Path, bad: str) -> None:
    path = write_synthetic(tmp_path / "x.dcm", overrides={"SeriesInstanceUID": bad})
    inspection = inspect_file(path)
    assert inspection.validation.status is ValidationStatus.INVALID
    assert "UID_INVALID" in codes(inspection)
    assert inspection.metadata is not None
    assert inspection.metadata.identifiers.series_instance_uid == bad  # kept verbatim
    assert bad not in json.dumps(inspection.validation.to_dict())  # value never echoed


def test_leading_zero_uid_is_a_warning(tmp_path: Path) -> None:
    uid = "1.2.826.0.1.3680043.8.498.0000000001"  # the Gateway contract example
    path = write_synthetic(tmp_path / "x.dcm", overrides={"StudyInstanceUID": uid})
    inspection = inspect_file(path)
    assert inspection.validation.status is ValidationStatus.VALID_WITH_WARNINGS
    assert codes(inspection) == {"UID_NON_CONFORMANT"}


def test_sop_instance_mismatch_with_file_meta_is_invalid(tmp_path: Path, dcm: Path) -> None:
    import pydicom

    ds = pydicom.dcmread(dcm)
    ds.SOPInstanceUID = "1.2.3.4.5.6"
    tampered = tmp_path / "tampered.dcm"
    ds.save_as(tampered)
    assert "SOP_INSTANCE_UID_MISMATCH" in codes(inspect_file(tampered))


def test_warnings_for_missing_recommended_data(tmp_path: Path) -> None:
    path = write_synthetic(
        tmp_path / "x.dcm",
        overrides={"Modality": None, "PatientID": None, "StudyDate": "2026-09-29"},
    )
    inspection = inspect_file(path)
    assert inspection.validation.status is ValidationStatus.VALID_WITH_WARNINGS
    assert codes(inspection) == {"MODALITY_MISSING", "PATIENT_ID_MISSING", "DATE_MALFORMED"}


def test_file_without_meta_is_rejected(tmp_path: Path) -> None:
    path = write_synthetic(tmp_path / "raw.dcm", file_meta=False)
    assert inspect_file(path).validation.status is ValidationStatus.INVALID


@pytest.mark.parametrize(
    ("uid", "problem"),
    [
        ("1.2.840.10008.1.2.1", None),
        ("0.1", None),
        ("1.02", UidProblem.NON_CONFORMANT),
        (None, UidProblem.MISSING),
        ("", UidProblem.MISSING),
        ("1.2.x", UidProblem.INVALID_CHARACTERS),
        ("1 .2", UidProblem.INVALID_CHARACTERS),
        ("1..2", UidProblem.EMPTY_COMPONENT),
        ("1." + "1" * 63, UidProblem.TOO_LONG),
    ],
)
def test_uid_rules(uid: str | None, problem: UidProblem | None) -> None:
    assert check_uid(uid).problem == problem


# ------------------------------------------------------------ PHI-safe logging & CLI


@pytest.fixture
def captured_logs() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    previous = root.level
    root.setLevel(logging.DEBUG)
    yield stream
    root.removeHandler(handler)
    root.setLevel(previous)


def test_logging_redacts_phi_keys(captured_logs: io.StringIO, dcm: Path) -> None:
    md = inspect_file(dcm).metadata
    assert md is not None
    logger = logging.getLogger("test.dicom")
    logger.info("dicom.inspected", extra={"event": "dicom.inspected", **md.log_fields()})
    # even a careless caller passing PHI under PHI keys gets redacted
    logger.info(
        "careless",
        extra={
            "patient_name": md.patient.patient_name,
            "patient_id": md.patient.patient_id,
            "accession_number": md.patient.accession_number,
            "patient_birth_date": md.patient.patient_birth_date,
        },
    )
    output = captured_logs.getvalue()
    for value in PHI_VALUES:
        assert value not in output
    assert STUDY_UID in output


def test_cli_default_output_has_no_phi(
    dcm: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OCULAR_ENV", "development")
    assert inspect_dicom(dcm, as_json=False, show_phi=False) == 0
    out = capsys.readouterr().out
    for expected in ("VALID", STUDY_UID, SERIES_UID, SOP_UID, "OPT", "SYNTH-OCT-1", "4x4"):
        assert expected in out
    assert hashlib.sha256(dcm.read_bytes()).hexdigest() in out
    for value in PHI_VALUES:
        assert value not in out

    assert inspect_dicom(dcm, as_json=True, show_phi=False) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["validation"]["status"] == "VALID"
    assert "sensitive" not in report
    assert not any(value in json.dumps(report) for value in PHI_VALUES)


def test_cli_show_phi_is_explicit_and_blocked_in_production(
    dcm: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OCULAR_ENV", "development")
    assert inspect_dicom(dcm, as_json=True, show_phi=True) == 0
    captured = capsys.readouterr()
    assert "WARNING" in captured.err
    assert json.loads(captured.out)["sensitive"]["patient"]["patient_id"] == "SYN-000123"

    monkeypatch.setenv("OCULAR_ENV", "production")
    assert inspect_dicom(dcm, as_json=True, show_phi=True) == 3
    assert "SYN-000123" not in capsys.readouterr().out

    monkeypatch.delenv("OCULAR_ENV")  # unset defaults to production semantics
    assert inspect_dicom(dcm, as_json=True, show_phi=True) == 3


def test_cli_exit_code_for_invalid(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.dcm"
    bad.write_bytes(b"nope")
    assert inspect_dicom(bad, as_json=False, show_phi=False) == 2
    assert "NOT_DICOM" in capsys.readouterr().out


def test_cli_entrypoint(dcm: Path) -> None:
    import subprocess
    import sys

    env = {**os.environ, "OCULAR_ENV": "development"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "app.cli", "inspect-dicom", str(dcm)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        cwd=Path(__file__).resolve().parents[1],
    )
    assert result.returncode == 0, result.stderr
    assert "VALID" in result.stdout
    assert "SYNTHETIC^PATIENT" not in result.stdout


# ------------------------------------------------------------ domain mapping


def test_build_imaging_graph(dcm: Path) -> None:
    inspection = inspect_file(dcm)
    assert inspection.metadata is not None and inspection.sha256 and inspection.size_bytes
    org, session, obj = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    key = original_object_key(org, session, obj)
    graph = build_imaging_graph(
        inspection.metadata,
        inspection.validation,
        organization_id=org,
        storage_key=key,
        sha256=inspection.sha256,
        size_bytes=inspection.size_bytes,
    )
    assert graph.study.study_instance_uid == STUDY_UID
    assert graph.study.study_date is not None and graph.study.study_date.isoformat() == "2026-09-29"
    assert graph.series.series_instance_uid == SERIES_UID
    assert graph.instance.sop_instance_uid == SOP_UID
    assert graph.instance.storage_key == key

    study_row = to_imaging_study_row(graph.study)
    assert study_row["source"] == "dicom" and study_row["status"] == "received"
    series_row = to_imaging_series_row(graph.series, uuid.uuid4())
    assert series_row["laterality"] == "R"
    instance_row = to_imaging_instance_row(graph.instance, uuid.uuid4(), uuid.uuid4())
    assert instance_row["original_filename"] is None
    assert instance_row["storage_path"] == key
    assert instance_row["metadata"]["sha256"] == inspection.sha256
    for value in PHI_VALUES:
        assert value not in key


def test_invalid_file_cannot_be_mapped(tmp_path: Path) -> None:
    path = write_synthetic(tmp_path / "x.dcm", overrides={"SOPInstanceUID": None})
    inspection = inspect_file(path)
    assert inspection.metadata is not None
    with pytest.raises(NotIngestable):
        build_imaging_graph(
            inspection.metadata,
            inspection.validation,
            organization_id=uuid.uuid4(),
            storage_key="k",
            sha256="0" * 64,
            size_bytes=1,
        )


@pytest.mark.parametrize(
    ("raw", "ok"), [("20260929", True), ("20261399", False), ("2026-09-29", False), (None, False)]
)
def test_parse_dicom_date_never_guesses(raw: str | None, ok: bool) -> None:
    assert (parse_dicom_date(raw) is not None) is ok


# ------------------------------------------------------------ patient matching


def _subject(dcm: Path) -> PatientMatchingInput:
    md = extract_metadata(read_dicom(dcm).dataset)
    return PatientMatchingInput.from_metadata(md)


def _candidate(**kw: object) -> PatientCandidate:
    base: dict[str, object] = {
        "patient_id": str(uuid.uuid4()),
        "external_id": "SYN-000123",
        "issuer": "OCULAR-TEST",
        "family_name": "Synthetic",
        "birth_date": parse_dicom_date("19580412"),
        "sex": "F",
    }
    base.update(kw)
    return PatientCandidate(**base)  # type: ignore[arg-type]


def test_matching_input_is_normalized_and_masked(dcm: Path) -> None:
    subject = _subject(dcm)
    assert subject.external_id == "SYN-000123"
    assert subject.family_name == "SYNTHETIC"
    assert subject.birth_date is not None
    assert "SYN" not in repr(subject)
    assert normalize_name_component("  José   da Silva ") == "JOSE DA SILVA"


def test_unique_trusted_identifier_matches(dcm: Path) -> None:
    candidate = _candidate()
    decision = decide_match(_subject(dcm), [candidate, _candidate(external_id="OTHER")])
    assert decision.outcome is MatchOutcome.MATCHED
    assert decision.patient_id == candidate.patient_id


def test_name_and_birth_date_alone_never_match(tmp_path: Path) -> None:
    path = write_synthetic(tmp_path / "x.dcm", overrides={"PatientID": None})
    decision = decide_match(_subject(path), [_candidate()])
    assert decision.outcome is MatchOutcome.UNMATCHED
    assert decision.patient_id is None


@pytest.mark.parametrize(
    ("candidates_kw", "reason"),
    [
        ([{}, {}], "identifier_shared_by_several_patients"),
        ([{"birth_date": parse_dicom_date("19600101")}], "birth_date_mismatch"),
        ([{"sex": "M"}], "sex_mismatch"),
        ([{"family_name": "Outro"}], "family_name_mismatch"),
    ],
)
def test_ambiguity_is_conflict(
    dcm: Path, candidates_kw: list[dict[str, object]], reason: str
) -> None:
    decision = decide_match(_subject(dcm), [_candidate(**kw) for kw in candidates_kw])
    assert decision.outcome is MatchOutcome.CONFLICT
    assert decision.reason == reason
    assert decision.patient_id is None


def test_identifier_from_other_issuer_does_not_match(dcm: Path) -> None:
    decision = decide_match(_subject(dcm), [_candidate(issuer="OTHER-HOSPITAL")])
    assert decision.outcome is MatchOutcome.UNMATCHED


def test_pydicom_never_leaks_phi_values_on_read(
    tmp_path: Path, captured_logs: io.StringIO, recwarn: pytest.WarningsRecorder
) -> None:
    """pydicom's value validation logs/warns WITH the offending value. A malformed
    PHI attribute must not end up in logs or warnings when the Gateway reads it."""
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # the *writer* may complain; we test the reader
        path = write_synthetic(
            tmp_path / "x.dcm",
            overrides={"PatientBirthDate": "12/04/1958-SECRET", "PatientSex": "FEMALE-SECRET"},
        )
    recwarn.clear()
    inspection = inspect_file(path)
    assert inspection.metadata is not None
    assert inspection.metadata.patient.patient_birth_date == "12/04/1958-SECRET"  # kept as-is
    assert "DATE_MALFORMED" in codes(inspection)
    leaked = captured_logs.getvalue() + " ".join(str(w.message) for w in recwarn)
    assert "SECRET" not in leaked
