"""CLI: generate-test-dicom, ingest-dicom, show-study, reconcile-imaging (PHI-safe output)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from pathlib import Path

import pydicom
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from app import cli
from app.core.config import get_settings
from app.dicom import ValidationStatus, inspect_file
from app.dicom.synthetic import SYNTHETIC_MARK
from tests.conftest import Seeder, make_settings
from tests.imaging_support import assert_no_phi, count


@pytest.fixture
def cli_env(
    database_url: str, db: AsyncEngine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Environment for `python -m app.cli ...` (main() reads settings from the env)."""
    root = tmp_path / "objects"
    for key, value in {
        "OCULAR_ENV": "test",
        "DATABASE_URL": database_url,
        "LOG_FORMAT": "json",
        "LOG_LEVEL": "INFO",
        "STORAGE_PROVIDER": "local",
        "STORAGE_LOCAL_ROOT": str(root),
    }.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    yield root
    get_settings.cache_clear()


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, object], str]:
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, json.loads(captured.out), captured.err


# ------------------------------------------------------------ generate-test-dicom


def test_generate_test_dicom_writes_a_valid_synthetic_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "sample.dcm"
    code, report, _ = run(capsys, "generate-test-dicom", str(out), "--frames", "3")
    assert code == 0 and report["synthetic"] is True
    inspection = inspect_file(out)
    assert inspection.validation.status is ValidationStatus.VALID
    assert inspection.sha256 == report["sha256"]
    md = inspection.metadata
    assert md is not None
    assert md.identifiers.sop_instance_uid == report["sop_instance_uid"]
    assert md.image.number_of_frames == 3 and md.series.modality == "OPT"
    assert (md.image.rows, md.image.columns) == (64, 64)
    ds = pydicom.dcmread(out)
    assert ds.PatientIdentityRemoved == "YES" and ds.DeidentificationMethod == SYNTHETIC_MARK
    assert len(ds.PixelData) == 64 * 64 * 3
    assert_no_phi(json.dumps(report))


def test_each_generation_has_new_uids_and_uids_from_reproduces_a_conflict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, a, _ = run(capsys, "generate-test-dicom", str(tmp_path / "a.dcm"))
    _, b, _ = run(capsys, "generate-test-dicom", str(tmp_path / "b.dcm"))
    assert a["sop_instance_uid"] != b["sop_instance_uid"]
    assert a["study_instance_uid"] != b["study_instance_uid"]
    _, c, _ = run(
        capsys,
        "generate-test-dicom",
        str(tmp_path / "c.dcm"),
        "--uids-from",
        str(tmp_path / "a.dcm"),
        "--pixel-seed",
        "9",
    )
    for uid in ("study_instance_uid", "series_instance_uid", "sop_instance_uid"):
        assert c[uid] == a[uid]
    assert c["sha256"] != a["sha256"]


# ------------------------------------------------------------ ingest-dicom


def test_cli_ingest_stored_replay_conflict_invalid(
    cli_env: Path, seed: Seeder, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sample = tmp_path / "sample.dcm"
    run(capsys, "generate-test-dicom", str(sample))

    code, stored, err = run(capsys, "ingest-dicom", str(sample))
    assert code == 0 and stored["status"] == "stored" and stored["duplicated"] is False
    for field in (
        "study_id", "series_id", "instance_id", "study_instance_uid", "series_instance_uid",
        "sop_instance_uid", "sha256", "storage_key", "duplicated",
    ):  # fmt: skip
        assert stored[field] is not None, field
    assert stored["organization_id"] == str(cli.LOCAL_LAB_ORG_ID)  # dev org created on demand
    assert (cli_env / str(stored["storage_key"])).is_file()
    assert_no_phi(json.dumps(stored))
    assert_no_phi(err)  # structured logs go to stderr, never PHI
    assert '"event": "imaging.instance.stored"' in err

    code, replay, _ = run(capsys, "ingest-dicom", str(sample))
    assert code == 0 and replay["status"] == "duplicate" and replay["duplicated"] is True
    assert replay["instance_id"] == stored["instance_id"]

    tampered = tmp_path / "tampered.dcm"
    run(
        capsys,
        "generate-test-dicom",
        str(tampered),
        "--uids-from",
        str(sample),
        "--pixel-seed",
        "4",
    )
    code, conflict, _ = run(capsys, "ingest-dicom", str(tampered))
    assert code == cli.EXIT_CONFLICT == 4
    assert conflict["status"] == "conflict" and conflict["code"] == "DICOM_INSTANCE_CONFLICT"
    assert conflict["instance_id"] == stored["instance_id"]

    junk = tmp_path / "junk.dcm"
    junk.write_bytes(b"not a dicom file")
    code, invalid, _ = run(capsys, "ingest-dicom", str(junk))
    assert code == cli.EXIT_INVALID == 2
    assert invalid["code"] == "DICOM_INVALID" and invalid["issue_codes"] == ["NOT_DICOM"]


async def test_cli_ingest_with_explicit_organization(
    database_url: str, seed: Seeder, tmp_path: Path
) -> None:
    org = uuid.UUID(await seed.organization("Clínica CLI"))
    sample = tmp_path / "s.dcm"
    cli.generate_test_dicom(sample)
    settings = make_settings(database_url, storage_local_root=str(tmp_path / "objects"))
    code, report = await cli.ingest_dicom(sample, org, settings=settings)
    assert code == 0 and report["organization_id"] == str(org)
    assert await count(seed, "imaging_instances", org) == 1
    assert await count(seed, "organizations") == 1  # no dev org created


async def test_cli_storage_failure_exit_code(
    database_url: str, seed: Seeder, tmp_path: Path
) -> None:
    from app.storage import LocalFilesystemStorageProvider
    from tests.imaging_support import SpyStorage

    sample = tmp_path / "s.dcm"
    cli.generate_test_dicom(sample)
    storage = SpyStorage(LocalFilesystemStorageProvider(tmp_path / "o"), fail_puts=1)
    code, report = await cli.ingest_dicom(
        sample, None, settings=make_settings(database_url), storage=storage
    )
    assert code == cli.EXIT_STORAGE == 5 and report["code"] == "STORAGE_UNAVAILABLE"


async def test_imaging_cli_refuses_production(database_url: str, tmp_path: Path) -> None:
    prod = make_settings(database_url, OCULAR_ENV="production", log_format="json")
    with pytest.raises(SystemExit):
        await cli.ingest_dicom(tmp_path / "x.dcm", None, settings=prod)
    with pytest.raises(SystemExit):
        await cli.show_study(uuid.uuid4(), uuid.uuid4(), settings=prod)
    with pytest.raises(SystemExit):
        from datetime import timedelta

        await cli.reconcile_imaging(uuid.uuid4(), timedelta(0), settings=prod)


# ------------------------------------------------------------ show-study / reconcile


def test_cli_show_study_proves_study_series_instance_object(
    cli_env: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sample = tmp_path / "sample.dcm"
    run(capsys, "generate-test-dicom", str(sample))
    _, stored, _ = run(capsys, "ingest-dicom", str(sample))

    code, tree, _ = run(capsys, "show-study", str(stored["study_id"]), "--verify-storage")
    assert code == 0
    study = tree["study"]
    assert isinstance(study, dict)
    assert study["id"] == stored["study_id"] and study["status"] == "unmatched"
    series = tree["series"]
    assert isinstance(series, list) and len(series) == 1
    instance = series[0]["instances"][0]
    assert instance["id"] == stored["instance_id"] and instance["sha256"] == stored["sha256"]
    assert instance["storage"]["key"] == stored["storage_key"]
    assert instance["storage"]["status"] == "stored"
    assert instance["storage"]["verification"] == {"object_exists": True, "sha256_matches": True}
    assert_no_phi(json.dumps(tree))

    code, missing, _ = run(capsys, "show-study", str(uuid.uuid4()))
    assert code == 1 and missing["status"] == "not_found"


def test_cli_reconcile_imaging(cli_env: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, report, _ = run(capsys, "reconcile-imaging", "--older-than-minutes", "0")
    assert code == 0
    assert report == {"examined": 0, "completed": [], "missing_object": [], "checksum_mismatch": []}
