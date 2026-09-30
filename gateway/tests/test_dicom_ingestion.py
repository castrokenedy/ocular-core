"""DicomIngestionService: persistence, idempotency, conflicts, consistency, concurrency.

Real PostgreSQL (constraints/locks/ON CONFLICT) + local filesystem storage; the
same scenarios against MinIO live in test_imaging_integration.py.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.context import correlation_id_var
from app.core.logging import JsonFormatter
from app.dicom.synthetic import SyntheticUids, write_test_dicom
from app.domain.errors import (
    DicomInstanceConflict,
    DicomInvalid,
    DicomSeriesConflict,
    StorageIntegrityError,
    StorageUnavailableError,
)
from app.domain.patients.matching import PatientCandidate, PatientMatchingInput
from app.services.dicom_ingestion import DicomIngestionService
from app.services.imaging_query import get_study_tree
from app.storage import LocalFilesystemStorageProvider
from tests.conftest import Seeder
from tests.imaging_support import SpyStorage, assert_no_phi, count, dump, event_types

# ------------------------------------------------------------ fixtures


@pytest.fixture
async def sessions(
    database_url: str, db: AsyncEngine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(database_url, pool_size=20, max_overflow=20)
    yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    await engine.dispose()


@pytest.fixture
def storage(tmp_path: Path) -> LocalFilesystemStorageProvider:
    return LocalFilesystemStorageProvider(tmp_path / "objects")


@pytest.fixture
def service(
    sessions: async_sessionmaker[AsyncSession], storage: LocalFilesystemStorageProvider
) -> DicomIngestionService:
    return DicomIngestionService(sessions, storage)


@pytest.fixture
async def org(seed: Seeder) -> uuid.UUID:
    return uuid.UUID(await seed.organization("Clínica Imagem"))


@pytest.fixture
def dcm(tmp_path: Path) -> Path:
    path = tmp_path / "in" / "exam.dcm"
    path.parent.mkdir()
    write_test_dicom(path)
    return path


def variant(tmp_path: Path, name: str, **kwargs: object) -> Path:
    path = tmp_path / "in" / name
    path.parent.mkdir(exist_ok=True)
    write_test_dicom(path, **kwargs)  # type: ignore[arg-type]
    return path


# ------------------------------------------------------------ persistence


async def test_ingest_persists_original_study_series_instance(
    service: DicomIngestionService,
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
) -> None:
    original = dcm.read_bytes()  # noqa: ASYNC240 - test fixture I/O
    outcome = await service.ingest_file(dcm, org)

    assert outcome.status == "stored" and outcome.duplicated is False
    assert outcome.study_created and outcome.series_created
    # original: stored byte-for-byte, checksum verified, source untouched
    assert await storage.read_sha256(outcome.storage_key) == outcome.sha256
    stored_path = storage._path(outcome.storage_key)
    assert stored_path.read_bytes() == original
    assert dcm.read_bytes() == original  # noqa: ASYNC240 - test fixture I/O
    assert outcome.storage_key == (
        f"organizations/{org}/studies/{outcome.study_id}/series/{outcome.series_id}"
        f"/instances/{outcome.instance_id}/original.dcm"
    )

    study = (await seed.fetch("SELECT * FROM imaging_studies"))[0]
    assert study["id"] == outcome.study_id
    assert study["organization_id"] == org
    assert study["study_instance_uid"] == outcome.study_instance_uid
    assert study["patient_id"] is None and study["exam_id"] is None
    assert study["status"] == "unmatched" and study["match_result"] == "UNMATCHED"
    assert study["source"] == "dicom"
    assert study["study_date"] == date(2026, 1, 1) and study["study_time"] == "120000"
    assert study["accession_number"] == "SYNTHETIC-ACC-1"
    assert study["created_at"] is not None and study["updated_at"] is not None

    series = (await seed.fetch("SELECT * FROM imaging_series"))[0]
    assert series["study_id"] == outcome.study_id
    assert series["series_instance_uid"] == outcome.series_instance_uid
    assert (series["series_number"], series["modality"], series["laterality"]) == (1, "OPT", "R")
    assert series["metadata"]["manufacturer"] == "OCULAR-SYNTHETIC"
    assert series["metadata"]["manufacturer_model_name"] == "SYNTH-OCT-LAB"
    assert series["instance_count"] == 1

    instance = (await seed.fetch("SELECT * FROM imaging_instances"))[0]
    assert instance["id"] == outcome.instance_id
    assert (instance["study_id"], instance["series_id"]) == (outcome.study_id, outcome.series_id)
    assert instance["sop_instance_uid"] == outcome.sop_instance_uid
    assert instance["sop_class_uid"] == "1.2.840.10008.5.1.4.1.1.7.3"
    assert (instance["rows"], instance["columns"], instance["number_of_frames"]) == (64, 64, None)
    assert instance["photometric_interpretation"] == "MONOCHROME2"
    assert (instance["bits_allocated"], instance["bits_stored"]) == (8, 8)
    assert instance["transfer_syntax_uid"] == "1.2.840.10008.1.2.1"
    assert instance["sha256"] == outcome.sha256 and instance["size_bytes"] == len(original)
    assert instance["storage_path"] == outcome.storage_key
    assert instance["storage_status"] == "stored" and instance["stored_at"] is not None
    assert instance["storage_provider"] == "local"
    assert instance["original_filename"] is None  # never derived from the file name
    assert instance["mime_type"] == "application/dicom"

    assert await event_types(seed, org) == [
        "imaging.study.created",
        "imaging.series.created",
        "imaging.instance.stored",
        "processing.job.created",
    ]
    job = (await seed.fetch("SELECT * FROM processing_jobs"))[0]
    assert job["id"] == outcome.processing_job_id
    assert (job["type"], job["entity_type"], job["entity_id"]) == (
        "dicom_validation",
        "imaging_instance",
        outcome.instance_id,
    )
    assert job["status"] == "queued" and job["correlation_id"] == outcome.correlation_id
    actions = {r["action"] for r in await seed.fetch("SELECT action FROM audit_logs")}
    assert actions == {"imaging.study.received", "imaging.instance.created"}


async def test_multiframe_metadata_is_persisted(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, tmp_path: Path
) -> None:
    outcome = await service.ingest_file(variant(tmp_path, "mf.dcm", frames=5), org)
    row = (await seed.fetch("SELECT number_of_frames, sop_class_uid FROM imaging_instances"))[0]
    assert row["number_of_frames"] == 5
    assert row["sop_class_uid"] == "1.2.840.10008.5.1.4.1.1.77.1.5.4"
    assert outcome.status == "stored"


async def test_instances_of_one_series_share_study_and_series(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, tmp_path: Path
) -> None:
    base = SyntheticUids.fresh()
    outcomes = []
    for n in range(3):
        uids = SyntheticUids(
            base.study_instance_uid,
            base.series_instance_uid,
            SyntheticUids.fresh().sop_instance_uid,
        )
        outcomes.append(
            await service.ingest_file(
                variant(tmp_path, f"{n}.dcm", uids=uids, instance_number=n + 1), org
            )
        )
    assert len({o.study_id for o in outcomes}) == 1 and len({o.series_id for o in outcomes}) == 1
    assert [o.study_created for o in outcomes] == [True, False, False]
    assert await count(seed, "imaging_studies") == 1
    assert await count(seed, "imaging_series") == 1
    assert await count(seed, "imaging_instances") == 3
    assert (await seed.fetch("SELECT instance_count FROM imaging_series"))[0]["instance_count"] == 3
    assert (await event_types(seed, org)).count("imaging.study.created") == 1


# ------------------------------------------------------------ idempotency / conflicts


async def test_same_sop_same_checksum_is_an_idempotent_replay(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, dcm: Path
) -> None:
    first = await service.ingest_file(dcm, org)
    events_before = await event_types(seed, org)
    second = await service.ingest_file(dcm, org)

    assert second.status == "duplicate" and second.duplicated is True
    assert (second.study_id, second.series_id, second.instance_id) == (
        first.study_id,
        first.series_id,
        first.instance_id,
    )
    assert second.storage_key == first.storage_key and second.processing_job_id is None
    assert not second.study_created and not second.series_created
    for table in ("imaging_studies", "imaging_series", "imaging_instances", "processing_jobs"):
        assert await count(seed, table) == 1, table
    assert await event_types(seed, org) == events_before  # no duplicated events
    assert (await seed.fetch("SELECT instance_count FROM imaging_series"))[0]["instance_count"] == 1


async def test_same_sop_different_checksum_is_an_explicit_conflict(
    service: DicomIngestionService,
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
    tmp_path: Path,
) -> None:
    first = await service.ingest_file(dcm, org)
    tampered = variant(tmp_path, "same-sop.dcm", uids=SyntheticUids.from_file(dcm), pixel_seed=9)

    with pytest.raises(DicomInstanceConflict) as info:
        await service.ingest_file(tampered, org)
    assert info.value.code == "DICOM_INSTANCE_CONFLICT" and info.value.http_status == 409
    assert info.value.reason == "sha256_differs"
    assert info.value.instance_id == str(first.instance_id)

    # nothing overwritten: DB row and stored original keep the first content
    row = (await seed.fetch("SELECT sha256, storage_status FROM imaging_instances"))[0]
    assert row == {"sha256": first.sha256, "storage_status": "stored"}
    assert await storage.read_sha256(first.storage_key) == first.sha256
    assert await count(seed, "imaging_instances") == 1
    assert await count(seed, "processing_jobs") == 1
    types = await event_types(seed, org)
    assert types.count("imaging.instance.conflict") == 1
    conflict = (
        await seed.fetch(
            "SELECT payload FROM event_log WHERE event_type = 'imaging.instance.conflict'"
        )
    )[0]["payload"]
    assert conflict["existing_sha256"] == first.sha256
    assert conflict["incoming_sha256"] != first.sha256
    audit = await seed.fetch(
        "SELECT action FROM audit_logs WHERE action = 'imaging.instance.conflict'"
    )
    assert len(audit) == 1


async def test_conflict_rolls_back_study_and_series_created_by_the_attempt(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, dcm: Path, tmp_path: Path
) -> None:
    await service.ingest_file(dcm, org)
    reused_sop = SyntheticUids(
        SyntheticUids.fresh().study_instance_uid,
        SyntheticUids.fresh().series_instance_uid,
        SyntheticUids.from_file(dcm).sop_instance_uid,
    )
    with pytest.raises(DicomInstanceConflict):
        await service.ingest_file(variant(tmp_path, "x.dcm", uids=reused_sop, pixel_seed=3), org)
    assert await count(seed, "imaging_studies") == 1
    assert await count(seed, "imaging_series") == 1


async def test_legacy_row_without_checksum_is_never_overwritten(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, dcm: Path
) -> None:
    """A row written by the frontend (no sha256) cannot be verified → conflict, not replay."""
    uids = SyntheticUids.from_file(dcm)
    study_id, series_id = uuid.uuid4(), uuid.uuid4()
    await seed.execute(
        "INSERT INTO imaging_studies (id, organization_id, study_instance_uid, source, status) "
        "VALUES (:id, :org, :uid, 'upload', 'received')",
        id=str(study_id), org=str(org), uid=uids.study_instance_uid,
    )  # fmt: skip
    await seed.execute(
        "INSERT INTO imaging_series (id, organization_id, study_id, series_instance_uid) "
        "VALUES (:id, :org, :study, :uid)",
        id=str(series_id), org=str(org), study=str(study_id), uid=uids.series_instance_uid,
    )  # fmt: skip
    await seed.execute(
        "INSERT INTO imaging_instances (organization_id, study_id, series_id, sop_instance_uid, "
        "storage_path) VALUES (:org, :study, :series, :sop, 'exam-images/legacy.png')",
        org=str(org), study=str(study_id), series=str(series_id), sop=uids.sop_instance_uid,
    )  # fmt: skip
    with pytest.raises(DicomInstanceConflict) as info:
        await service.ingest_file(dcm, org)
    assert info.value.reason == "legacy_row_without_checksum"
    row = (await seed.fetch("SELECT storage_path, sha256 FROM imaging_instances"))[0]
    assert row == {"storage_path": "exam-images/legacy.png", "sha256": None}


async def test_series_uid_reused_by_another_study_is_rejected(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, dcm: Path, tmp_path: Path
) -> None:
    await service.ingest_file(dcm, org)
    other = SyntheticUids(
        SyntheticUids.fresh().study_instance_uid,
        SyntheticUids.from_file(dcm).series_instance_uid,
        SyntheticUids.fresh().sop_instance_uid,
    )
    with pytest.raises(DicomSeriesConflict):
        await service.ingest_file(variant(tmp_path, "s.dcm", uids=other), org)
    assert await count(seed, "imaging_studies") == 1  # the attempt's study was rolled back
    assert await count(seed, "imaging_instances") == 1


async def test_invalid_dicom_is_rejected_without_side_effects(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, dcm: Path, tmp_path: Path
) -> None:
    not_dicom = tmp_path / "in" / "report.pdf"
    not_dicom.write_bytes(b"%PDF-1.7 not dicom")
    truncated = tmp_path / "in" / "t.dcm"
    truncated.write_bytes(dcm.read_bytes()[:300])  # noqa: ASYNC240 - test fixture I/O
    for path in (not_dicom, truncated):
        with pytest.raises(DicomInvalid) as info:
            await service.ingest_file(path, org)
        assert info.value.issue_codes
    assert info.value.http_status == 422
    for table in ("imaging_studies", "imaging_instances", "event_log", "processing_jobs"):
        assert await count(seed, table) == 0, table


# ------------------------------------------------------------ patient matching


async def test_study_stays_unmatched_without_a_trusted_candidate(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, dcm: Path
) -> None:
    outcome = await service.ingest_file(dcm, org)
    assert outcome.match_outcome == "UNMATCHED" and outcome.study_status == "unmatched"
    study = (await seed.fetch("SELECT patient_id, status, metadata FROM imaging_studies"))[0]
    assert study["patient_id"] is None and study["status"] == "unmatched"
    assert study["metadata"]["match_reason"] == "identifier_not_found"
    assert await count(seed, "imaging_studies") == 1  # no patient invented from the name


def _provider(candidate: PatientCandidate):  # type: ignore[no-untyped-def]
    async def provider(_org: uuid.UUID, _subject: PatientMatchingInput) -> list[PatientCandidate]:
        return [candidate]

    return provider


async def test_unique_trusted_identifier_matches_and_contradiction_does_not(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    patient = str(uuid.uuid4())
    good = PatientCandidate(
        patient, "SYNTHETIC-0001", "OCULAR-LOCAL-LAB", "OCULAR", date(1900, 1, 1), "O"
    )
    matched = await DicomIngestionService(
        sessions, storage, candidate_provider=_provider(good)
    ).ingest_file(variant(tmp_path, "m.dcm"), org)
    assert matched.match_outcome == "MATCHED" and matched.study_status == "matched"

    wrong_birth = PatientCandidate(
        patient, "SYNTHETIC-0001", "OCULAR-LOCAL-LAB", "OCULAR", date(1950, 5, 5), "O"
    )
    conflict = await DicomIngestionService(
        sessions, storage, candidate_provider=_provider(wrong_birth)
    ).ingest_file(variant(tmp_path, "c.dcm"), org)
    assert conflict.match_outcome == "CONFLICT" and conflict.study_status == "unmatched"

    rows = {
        r["id"]: r
        for r in await seed.fetch("SELECT id, patient_id, match_result FROM imaging_studies")
    }
    assert str(rows[matched.study_id]["patient_id"]) == patient
    assert rows[conflict.study_id]["patient_id"] is None


# ------------------------------------------------------------ tenancy / uniqueness


async def test_tenant_isolation(
    service: DicomIngestionService,
    sessions: async_sessionmaker[AsyncSession],
    seed: Seeder,
    dcm: Path,
) -> None:
    org_a = uuid.UUID(await seed.organization("A"))
    org_b = uuid.UUID(await seed.organization("B"))
    a = await service.ingest_file(dcm, org_a)
    b = await service.ingest_file(dcm, org_b)  # same UIDs, other tenant: NOT a duplicate

    assert a.status == b.status == "stored"
    assert a.study_id != b.study_id and a.instance_id != b.instance_id
    assert a.storage_key.startswith(f"organizations/{org_a}/")
    assert b.storage_key.startswith(f"organizations/{org_b}/")
    assert await count(seed, "imaging_instances", org_a) == 1
    assert await count(seed, "imaging_instances", org_b) == 1
    async with sessions() as session:
        assert await get_study_tree(session, org_b, a.study_id) is None  # invisible cross-tenant
        own = await get_study_tree(session, org_b, b.study_id)
        assert own is not None and [i.id for i in own.instances] == [b.instance_id]


@pytest.mark.parametrize(
    ("table", "column"),
    [
        ("imaging_studies", "study_instance_uid"),
        ("imaging_series", "series_instance_uid"),
        ("imaging_instances", "sop_instance_uid"),
    ],
)
async def test_uid_uniqueness_is_enforced_by_the_database(
    service: DicomIngestionService,
    db: AsyncEngine,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
    table: str,
    column: str,
) -> None:
    await service.ingest_file(dcm, org)
    clone = ", ".join(
        f"'{uuid.uuid4()}'::uuid" if c == "id" else c
        for c in [r["column_name"] for r in await seed.fetch(
            "SELECT column_name FROM information_schema.columns WHERE table_name = :t "
            "ORDER BY ordinal_position", t=table,
        )]
    )  # fmt: skip
    with pytest.raises(IntegrityError, match="uniq"):
        async with db.begin() as conn:
            await conn.execute(text(f"INSERT INTO {table} SELECT {clone} FROM {table}"))
    other_org = await seed.organization("Outra")
    async with db.begin() as conn:  # same UID in another organization is allowed
        await conn.execute(
            text(f"INSERT INTO {table} SELECT {clone} FROM {table}".replace(
                "organization_id", f"'{other_org}'::uuid AS organization_id"
            ))
        )  # fmt: skip
    rows = await seed.fetch(f"SELECT count(DISTINCT {column}) AS n, count(*) AS total FROM {table}")
    assert rows[0] == {"n": 1, "total": 2}


# ------------------------------------------------------------ storage / DB consistency


async def test_storage_failure_leaves_a_pending_intent_and_retry_completes_it(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
) -> None:
    flaky = SpyStorage(storage, fail_puts=1)
    service = DicomIngestionService(sessions, flaky)
    with pytest.raises(StorageUnavailableError) as info:
        await service.ingest_file(dcm, org)
    assert info.value.http_status == 503

    pending = (await seed.fetch("SELECT id, storage_status, storage_path FROM imaging_instances"))[
        0
    ]
    assert pending["storage_status"] == "pending"  # the DB never claims a missing object
    assert await storage.exists(pending["storage_path"]) is False
    assert "imaging.instance.stored" not in await event_types(seed, org)
    assert await count(seed, "processing_jobs") == 0

    retry = await service.ingest_file(dcm, org)  # same file → resumes the intent
    assert retry.status == "stored" and retry.instance_id == pending["id"]
    assert retry.storage_key == pending["storage_path"]
    assert await count(seed, "imaging_instances") == 1
    assert await count(seed, "processing_jobs") == 1
    assert (await event_types(seed, org)).count("imaging.instance.stored") == 1
    assert "delete" not in flaky.calls


async def test_database_failure_after_upload_is_healed_by_retry(
    service: DicomIngestionService,
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_finalize = service._finalize

    async def db_down(*args: object, **kwargs: object) -> None:
        raise ConnectionError("database went away")

    monkeypatch.setattr(service, "_finalize", db_down)
    with pytest.raises(ConnectionError):
        await service.ingest_file(dcm, org)
    row = (
        await seed.fetch("SELECT id, storage_status, storage_path, sha256 FROM imaging_instances")
    )[0]
    assert row["storage_status"] == "pending"
    assert await storage.read_sha256(row["storage_path"]) == row["sha256"]  # object kept
    assert await count(seed, "processing_jobs") == 0

    monkeypatch.setattr(service, "_finalize", original_finalize)
    retry = await service.ingest_file(dcm, org)
    assert retry.status == "stored" and retry.instance_id == row["id"]
    assert await count(seed, "processing_jobs") == 1
    assert (await seed.fetch("SELECT storage_status FROM imaging_instances"))[0][
        "storage_status"
    ] == "stored"


async def test_reconciliation_completes_verified_intents_and_never_deletes(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy = SpyStorage(storage)
    service = DicomIngestionService(sessions, spy)
    # A: uploaded, then the DB commit failed → object present, row pending
    uploaded = variant(tmp_path, "a.dcm")

    async def db_down(*args: object, **kwargs: object) -> None:
        raise ConnectionError("db down")

    original_finalize = service._finalize
    monkeypatch.setattr(service, "_finalize", db_down)
    with pytest.raises(ConnectionError):
        await service.ingest_file(uploaded, org)
    monkeypatch.setattr(service, "_finalize", original_finalize)
    # B: storage down → row pending, no object
    spy.fail_puts = 1
    with pytest.raises(StorageUnavailableError):
        await service.ingest_file(variant(tmp_path, "b.dcm"), org)

    ids = {
        r["storage_path"].split("/instances/")[1].split("/")[0]: r["id"]
        for r in await seed.fetch("SELECT id, storage_path FROM imaging_instances")
    }
    assert len(ids) == 2
    # grace period: nothing is touched while an ingestion may still be running
    assert (await service.reconcile_pending(org, older_than=timedelta(minutes=15))).examined == 0

    report = await service.reconcile_pending(org, older_than=timedelta(0))
    assert report.examined == 2
    assert len(report.completed) == 1 and len(report.missing_object) == 1
    assert report.checksum_mismatch == []
    statuses = {
        r["id"]: r["storage_status"]
        for r in await seed.fetch("SELECT id, storage_status FROM imaging_instances")
    }
    assert statuses[report.completed[0]] == "stored"
    assert statuses[report.missing_object[0]] == "pending"  # reported, not deleted
    assert await count(seed, "processing_jobs") == 1
    assert "delete" not in spy.calls
    # running it again is a no-op for the completed one
    again = await service.reconcile_pending(org, older_than=timedelta(0))
    assert again.completed == [] and again.missing_object == report.missing_object


async def test_reconciliation_flags_objects_that_do_not_match_the_database(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
    tmp_path: Path,
) -> None:
    service = DicomIngestionService(sessions, SpyStorage(storage, fail_puts=1))
    with pytest.raises(StorageUnavailableError):
        await service.ingest_file(dcm, org)
    key = (await seed.fetch("SELECT storage_path FROM imaging_instances"))[0]["storage_path"]
    intruder = tmp_path / "other.bin"
    intruder.write_bytes(b"not the original")
    import hashlib

    await storage.put_object(
        key, intruder, content_type="application/dicom",
        sha256=hashlib.sha256(b"not the original").hexdigest(),
    )  # fmt: skip
    report = await service.reconcile_pending(org, older_than=timedelta(0))
    assert len(report.checksum_mismatch) == 1 and report.completed == []
    assert (await seed.fetch("SELECT storage_status FROM imaging_instances"))[0][
        "storage_status"
    ] == "pending"


async def test_readback_verification_failure_keeps_the_intent_pending(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
) -> None:
    service = DicomIngestionService(
        sessions, SpyStorage(storage, corrupt_readback=True), verify_readback=True
    )
    with pytest.raises(StorageIntegrityError):
        await service.ingest_file(dcm, org)
    assert (await seed.fetch("SELECT storage_status FROM imaging_instances"))[0][
        "storage_status"
    ] == "pending"
    assert await count(seed, "processing_jobs") == 0


async def test_replay_restores_an_object_that_vanished(
    service: DicomIngestionService,
    storage: LocalFilesystemStorageProvider,
    org: uuid.UUID,
    dcm: Path,
) -> None:
    first = await service.ingest_file(dcm, org)
    await storage.delete(first.storage_key)  # simulated loss outside the pipeline
    replay = await service.ingest_file(dcm, org)
    assert replay.duplicated and replay.object_restored
    assert await storage.read_sha256(first.storage_key) == first.sha256


# ------------------------------------------------------------ concurrency


async def test_concurrent_ingestion_of_the_same_file_creates_one_instance(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
) -> None:
    services = [DicomIngestionService(sessions, storage) for _ in range(10)]
    outcomes = await asyncio.gather(*(s.ingest_file(dcm, org) for s in services))

    assert sorted(o.status for o in outcomes).count("stored") == 1
    assert len({o.instance_id for o in outcomes}) == 1
    for table in ("imaging_studies", "imaging_series", "imaging_instances", "processing_jobs"):
        assert await count(seed, table) == 1, table
    types = await event_types(seed, org)
    for event in ("imaging.study.created", "imaging.series.created", "imaging.instance.stored"):
        assert types.count(event) == 1, event
    assert (await seed.fetch("SELECT instance_count FROM imaging_series"))[0]["instance_count"] == 1


async def test_concurrent_ingestion_of_one_series(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    base = SyntheticUids.fresh()
    files = [
        variant(
            tmp_path,
            f"{n}.dcm",
            uids=SyntheticUids(
                base.study_instance_uid,
                base.series_instance_uid,
                SyntheticUids.fresh().sop_instance_uid,
            ),
            instance_number=n,
        )
        for n in range(1, 9)
    ]
    outcomes = await asyncio.gather(
        *(DicomIngestionService(sessions, storage).ingest_file(f, org) for f in files)
    )
    assert all(o.status == "stored" for o in outcomes)
    assert await count(seed, "imaging_studies") == 1
    assert await count(seed, "imaging_series") == 1
    assert await count(seed, "imaging_instances") == 8
    assert (await seed.fetch("SELECT instance_count FROM imaging_series"))[0]["instance_count"] == 8
    assert (await event_types(seed, org)).count("imaging.study.created") == 1


# ------------------------------------------------------------ PHI / observability


async def test_logs_events_jobs_and_audit_are_phi_free(
    service: DicomIngestionService,
    seed: Seeder,
    org: uuid.UUID,
    dcm: Path,
    tmp_path: Path,
) -> None:
    # Format at emit time, like the real stdout handler (context vars are read then).
    lines: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            lines.append(self.format(record))

    handler = Capture()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    previous_level = root.level
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    try:
        outcome = await service.ingest_file(dcm, org)
        await service.ingest_file(dcm, org)  # replay
        with pytest.raises(DicomInstanceConflict):
            await service.ingest_file(
                variant(tmp_path, "c.dcm", uids=SyntheticUids.from_file(dcm), pixel_seed=5), org
            )
    finally:
        root.removeHandler(handler)
        root.setLevel(previous_level)

    logged = "\n".join(lines)
    assert "imaging.instance.stored" in logged and "imaging.instance.conflict" in logged
    assert_no_phi(logged)
    records = [json.loads(line) for line in lines]
    stored = next(r for r in records if r["event"] == "imaging.instance.stored")
    assert stored["organization_id"] == str(org)
    assert stored["correlation_id"] == outcome.correlation_id
    assert stored["study_id"] == str(outcome.study_id)
    assert stored["series_id"] == str(outcome.series_id)
    assert stored["instance_id"] == str(outcome.instance_id)

    assert_no_phi(dump(outcome.to_dict()))
    assert_no_phi(dump(await seed.fetch("SELECT payload FROM event_log")))
    assert_no_phi(dump(await seed.fetch("SELECT metadata FROM processing_jobs")))
    assert_no_phi(dump(await seed.fetch("SELECT metadata FROM audit_logs")))
    assert_no_phi(outcome.storage_key)


async def test_request_correlation_id_is_propagated(
    service: DicomIngestionService, seed: Seeder, org: uuid.UUID, dcm: Path
) -> None:
    token = correlation_id_var.set("req-corr-42")
    try:
        outcome = await service.ingest_file(dcm, org)
    finally:
        correlation_id_var.reset(token)
    assert outcome.correlation_id == "req-corr-42"
    ids = {r["correlation_id"] for r in await seed.fetch("SELECT correlation_id FROM event_log")}
    assert ids == {"req-corr-42"}
    job = (await seed.fetch("SELECT correlation_id FROM processing_jobs"))[0]
    assert job["correlation_id"] == "req-corr-42"


# ------------------------------------------------------------ least-privilege role (RLS)

LOGIN_ROLE = "ocular_gateway_app_test"
LOGIN_PASSWORD = "gw_local_test_only"


@pytest.fixture
async def restricted_sessions(
    database_url: str, db: AsyncEngine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    async with db.begin() as conn:
        await conn.execute(
            text(
                f"""
                DO $$ BEGIN
                  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{LOGIN_ROLE}') THEN
                    CREATE ROLE {LOGIN_ROLE} LOGIN PASSWORD '{LOGIN_PASSWORD}'
                      NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
                  END IF;
                END $$
                """
            )
        )
        await conn.execute(text(f"GRANT ocular_gateway TO {LOGIN_ROLE}"))
        await conn.execute(
            text(f"GRANT CONNECT ON DATABASE {make_url(database_url).database} TO {LOGIN_ROLE}")
        )
    url = make_url(database_url).set(username=LOGIN_ROLE, password=LOGIN_PASSWORD)
    engine = create_async_engine(url)
    yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    await engine.dispose()


async def test_ingestion_runs_as_the_least_privilege_role(
    restricted_sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    dcm: Path,
    tmp_path: Path,
) -> None:
    org_a = uuid.UUID(await seed.organization("A"))
    org_b = uuid.UUID(await seed.organization("B"))
    service = DicomIngestionService(restricted_sessions, storage)
    first = await service.ingest_file(dcm, org_a)
    assert first.status == "stored"
    assert (await service.ingest_file(dcm, org_a)).duplicated
    with pytest.raises(DicomInstanceConflict):
        await service.ingest_file(
            variant(tmp_path, "c.dcm", uids=SyntheticUids.from_file(dcm), pixel_seed=1), org_a
        )
    assert (await service.reconcile_pending(org_a, older_than=timedelta(0))).examined == 0

    async with restricted_sessions() as session:
        # RLS: org B's context sees nothing of org A, even without a WHERE clause
        await session.execute(
            text("SELECT set_config('app.organization_id', :v, true)"), {"v": str(org_b)}
        )
        for table in ("imaging_studies", "imaging_series", "imaging_instances"):
            rows = (await session.execute(text(f"SELECT id FROM {table}"))).all()
            assert rows == [], table
        await session.rollback()
        with pytest.raises(Exception, match="permission denied"):
            await session.execute(text("DELETE FROM imaging_instances"))
