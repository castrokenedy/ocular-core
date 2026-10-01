"""Patient association: exact candidate retrieval + the explicit, audited manual link."""

from __future__ import annotations

import json
import uuid
from datetime import date
from importlib import import_module
from pathlib import Path
from typing import Any

import httpx
import pydicom
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.cli import create_dev_patient, link_study_patient
from app.dicom.synthetic import write_test_dicom
from app.domain.errors import InvalidRequest, NotFound, PatientLinkConflict
from app.domain.patients.matching import MatchOutcome, PatientMatchingInput, decide_match
from app.repositories.patients import _as_date
from app.services.dicom_ingestion import DicomIngestionService
from app.services.patient_association import (
    PATIENT_LINKED_EVENT,
    LinkActor,
    StudyPatientLinkService,
    candidate_provider,
    database_patient_candidates,
)
from app.storage.local import LocalFilesystemStorageProvider
from tests.conftest import Seeder, make_settings
from tests.test_dicom_ingestion import restricted_sessions  # noqa: F401 - fixture
from tests.test_viewer_api import API, Lab, get, lab, member, viewer_client  # noqa: F401

ACTOR = LinkActor("cli", "e2e-operator")
patient_migration = import_module("migrations.versions.0007_patient_association")


async def patient(
    seed: Seeder,
    org: str,
    *,
    mrn: str | None = None,
    dob: date | None = None,
    sex: str | None = None,
) -> uuid.UUID:
    patient_id = uuid.uuid4()
    await seed.execute(
        "INSERT INTO patients (id, organization_id, name, medical_record_number, dob, sex) "
        "VALUES (:id, :org, 'TEST PATIENT (FICTITIOUS)', :mrn, :dob, :sex)",
        id=str(patient_id), org=org, mrn=mrn, dob=dob, sex=sex,
    )  # fmt: skip
    return patient_id


def subject(external_id: str | None, **overrides: Any) -> PatientMatchingInput:
    values: dict[str, Any] = {
        "external_id": external_id,
        "issuer": None,
        "family_name": None,
        "given_name": None,
        "birth_date": None,
        "sex": None,
    }
    return PatientMatchingInput(**(values | overrides))


async def counts(seed: Seeder, org: str) -> dict[str, int]:
    out = {}
    for table in ("imaging_derivatives", "processing_jobs", "imaging_studies"):
        rows = await seed.fetch(
            f"SELECT count(*) AS n FROM {table} WHERE organization_id = :org",
            org=org,
        )
        out[table] = rows[0]["n"]
    return out


# ------------------------------------------------------------ candidate retrieval


async def test_candidate_retrieval_is_exact_and_tenant_scoped(
    restricted_sessions: async_sessionmaker[AsyncSession],  # noqa: F811
    seed: Seeder,
) -> None:
    org, other = await seed.organization("A"), await seed.organization("B")
    provide = database_patient_candidates(restricted_sessions)  # least-privilege role + RLS
    org_id = uuid.UUID(org)

    # 0 candidates → UNMATCHED (other tenant's identical MRN is never a candidate)
    await patient(seed, other, mrn="MRN-1")
    found = await provide(org_id, subject("MRN-1"))
    assert found == [] and decide_match(subject("MRN-1"), found).outcome is MatchOutcome.UNMATCHED

    # 1 strong candidate → MATCHED, with that patient
    only = await patient(seed, org, mrn="MRN-1", dob=date(1980, 2, 3), sex="Feminino")
    found = await provide(org_id, subject("MRN-1"))
    decision = decide_match(subject("MRN-1"), found)
    assert decision.outcome is MatchOutcome.MATCHED and decision.patient_id == str(only)
    assert found[0].sex == "F"  # platform vocabulary normalized for comparison

    # no fuzzy matching: case, spacing and prefixes are different identifiers
    for near in ("mrn-1", "MRN-1 ", "MRN-10", "MRN"):
        assert await provide(org_id, subject(near)) == []

    # contradicting demographics → CONFLICT, never an association
    contradicted = subject("MRN-1", sex="M")
    assert decide_match(contradicted, found).outcome is MatchOutcome.CONFLICT

    # DICOM with an issuer: the platform has no issuer → not the same identifier
    assert decide_match(subject("MRN-1", issuer="HOSP"), found).outcome is MatchOutcome.UNMATCHED

    # 2 candidates → CONFLICT (no arbitrary choice)
    await patient(seed, org, mrn="MRN-1")
    found = await provide(org_id, subject("MRN-1"))
    assert len(found) == 2
    decision = decide_match(subject("MRN-1"), found)
    assert decision.outcome is MatchOutcome.CONFLICT and decision.patient_id is None

    assert await provide(org_id, subject(None)) == []


async def test_ingestion_matches_only_a_unique_identifier(
    restricted_sessions: async_sessionmaker[AsyncSession],  # noqa: F811
    seed: Seeder,
    tmp_path: Path,
) -> None:
    org = await seed.organization("A")
    storage = LocalFilesystemStorageProvider(tmp_path / "objects")
    service = DicomIngestionService(
        restricted_sessions,
        storage,
        candidate_provider=database_patient_candidates(restricted_sessions),
    )

    def exam(name: str, patient_id: str, issuer: bool) -> Path:
        path = tmp_path / name
        write_test_dicom(path)
        ds = pydicom.dcmread(path)
        ds.PatientID = patient_id
        if not issuer:
            del ds.IssuerOfPatientID
        ds.save_as(path)
        return path

    target = await patient(seed, org, mrn="CLINIC-77")
    await patient(seed, org, mrn="SHARED-1")
    await patient(seed, org, mrn="SHARED-1")

    matched = await service.ingest_file(exam("a.dcm", "CLINIC-77", issuer=False), uuid.UUID(org))
    with_issuer = await service.ingest_file(exam("b.dcm", "CLINIC-77", issuer=True), uuid.UUID(org))
    shared = await service.ingest_file(exam("c.dcm", "SHARED-1", issuer=False), uuid.UUID(org))
    unknown = await service.ingest_file(exam("d.dcm", "NOBODY", issuer=False), uuid.UUID(org))

    rows = {
        r["id"]: r
        for r in await seed.fetch(
            "SELECT id, patient_id, status, match_result FROM imaging_studies"
        )
    }
    assert (rows[matched.study_id]["patient_id"], rows[matched.study_id]["match_result"]) == (
        target,
        "MATCHED",
    )
    assert rows[matched.study_id]["status"] == "matched"
    for outcome, result in (
        (with_issuer, "UNMATCHED"),
        (shared, "CONFLICT"),
        (unknown, "UNMATCHED"),
    ):
        assert rows[outcome.study_id]["patient_id"] is None
        assert rows[outcome.study_id]["match_result"] == result
        assert rows[outcome.study_id]["status"] == "unmatched"


# ------------------------------------------------------------ manual link


async def test_manual_link_shows_the_study_in_the_timeline_once(
    viewer_client: httpx.AsyncClient,  # noqa: F811
    lab: Lab,  # noqa: F811
    seed: Seeder,
) -> None:
    who = await member(seed, role="physician")
    outcome = await lab.exam(who["org"])
    org = uuid.UUID(who["org"])
    target = await patient(seed, who["org"])
    timeline = f"/patients/{target}/timeline"

    assert (await get(viewer_client, who, timeline))["items"] == []  # UNMATCHED: not shown
    before = await counts(seed, who["org"])
    derivatives_before = await seed.fetch(
        "SELECT id, derivative_sha256, storage_key FROM imaging_derivatives ORDER BY id"
    )
    sha_before = (await seed.fetch("SELECT sha256 FROM imaging_instances"))[0]["sha256"]

    service = StudyPatientLinkService(lab.sessions)
    link = await service.link_study_to_patient(
        organization_id=org,
        study_id=outcome.study_id,
        patient_id=target,
        actor=ACTOR,
        reason="local-e2e-validation",
    )
    assert (link.status, link.match_result, link.previous_match_result) == (
        "linked",
        "MANUAL",
        "UNMATCHED",
    )
    again = await service.link_study_to_patient(
        organization_id=org,
        study_id=outcome.study_id,
        patient_id=target,
        actor=ACTOR,
        reason="local-e2e-validation",
    )
    assert again.status == "already_linked"

    items = (await get(viewer_client, who, timeline))["items"]
    assert [i["study_id"] for i in items] == [str(outcome.study_id)]  # exactly once
    study = await get(viewer_client, who, f"/studies/{outcome.study_id}")
    assert (study["patient_id"], study["match_result"], study["status"]) == (
        str(target),
        "MANUAL",
        "matched",
    )

    # association only: nothing reprocessed, regenerated, copied or moved
    assert await counts(seed, who["org"]) == before
    assert (
        await seed.fetch(
            "SELECT id, derivative_sha256, storage_key FROM imaging_derivatives ORDER BY id"
        )
        == derivatives_before
    )
    assert (await seed.fetch("SELECT sha256 FROM imaging_instances"))[0]["sha256"] == sha_before

    events = await seed.fetch(
        "SELECT aggregate_id, payload FROM event_log WHERE event_type = :t", t=PATIENT_LINKED_EVENT
    )
    assert len(events) == 1  # the idempotent repeat emitted nothing
    payload = events[0]["payload"]
    assert payload == {
        "study_id": str(outcome.study_id),
        "patient_id": str(target),
        "actor_type": "cli",
        "actor_id": "e2e-operator",
        "reason": "local-e2e-validation",
        "previous_match_result": "UNMATCHED",
        "previous_status": "unmatched",
    }
    audits = await seed.fetch(
        "SELECT entity_id, user_id, metadata FROM audit_logs WHERE action = :t",
        t=PATIENT_LINKED_EVENT,
    )
    assert len(audits) == 1 and audits[0]["entity_id"] == outcome.study_id
    assert audits[0]["metadata"]["patient_id"] == str(target)
    for phi in ("OCULAR^SYNTHETIC^TEST", "SYNTHETIC-0001", "19000101"):
        assert phi not in str(payload) and phi not in str(audits[0]["metadata"])


async def test_manual_link_refusals(
    restricted_sessions: async_sessionmaker[AsyncSession],  # noqa: F811
    lab: Lab,  # noqa: F811
    seed: Seeder,
) -> None:
    org, other = await seed.organization("A"), await seed.organization("B")
    outcome = await lab.exam(org)
    other_outcome = await lab.exam(other)
    patient_a, patient_b = await patient(seed, org), await patient(seed, org)
    foreign_patient = await patient(seed, other)
    service = StudyPatientLinkService(restricted_sessions)  # least-privilege role + RLS

    async def link(study: uuid.UUID, pat: uuid.UUID, *, as_org: str = org, why: str = "e2e") -> Any:
        return await service.link_study_to_patient(
            organization_id=uuid.UUID(as_org),
            study_id=study,
            patient_id=pat,
            actor=ACTOR,
            reason=why,
        )

    for study, pat in (
        (outcome.study_id, foreign_patient),  # patient of another organization
        (other_outcome.study_id, patient_a),  # study of another organization
        (outcome.study_id, uuid.uuid4()),  # patient does not exist
        (uuid.uuid4(), patient_a),  # study does not exist
    ):
        with pytest.raises(NotFound):
            await link(study, pat)
    with pytest.raises(InvalidRequest):
        await link(outcome.study_id, patient_a, why="   ")

    assert (await link(outcome.study_id, patient_a)).status == "linked"
    with pytest.raises(PatientLinkConflict):  # no silent reassignment
        await link(outcome.study_id, patient_b)
    rows = await seed.fetch(
        "SELECT patient_id FROM imaging_studies WHERE id = :id", id=str(outcome.study_id)
    )
    assert rows[0]["patient_id"] == patient_a
    other_rows = await seed.fetch(
        "SELECT patient_id FROM imaging_studies WHERE id = :id", id=str(other_outcome.study_id)
    )
    assert other_rows[0]["patient_id"] is None
    events = await seed.fetch(
        "SELECT count(*) AS n FROM event_log WHERE event_type = :t", t=PATIENT_LINKED_EVENT
    )
    assert events[0]["n"] == 1


async def test_cli_link_and_production_gate(lab: Lab, seed: Seeder, database_url: str) -> None:  # noqa: F811
    org = await seed.organization("A")
    outcome = await lab.exam(org)
    settings = make_settings(database_url)
    code, created = await create_dev_patient(uuid.UUID(org), None, "LAB-1", settings=settings)
    assert code == 0 and created["synthetic"] is True
    target = uuid.UUID(created["patient_id"])

    code, report = await link_study_patient(
        uuid.UUID(org), outcome.study_id, target, "local-e2e-validation", "tester",
        settings=settings,
    )  # fmt: skip
    assert (code, report["status"], report["match_result"]) == (0, "linked", "MANUAL")
    code, report = await link_study_patient(
        uuid.UUID(org), outcome.study_id, uuid.uuid4(), "x", "tester", settings=settings
    )
    assert (code, report["code"]) == (3, "NOT_FOUND")
    other = uuid.UUID(
        (await create_dev_patient(uuid.UUID(org), None, None, settings=settings))[1]["patient_id"]
    )
    code, report = await link_study_patient(
        uuid.UUID(org), outcome.study_id, other, "x", "tester", settings=settings
    )
    assert (code, report["code"]) == (4, "PATIENT_LINK_CONFLICT")

    production = make_settings(database_url, OCULAR_ENV="production", log_format="json")
    with pytest.raises(SystemExit, match="PATIENT_LINK_CLI_ENABLED"):
        await link_study_patient(
            uuid.UUID(org), outcome.study_id, target, "x", "tester", settings=production
        )
    with pytest.raises(SystemExit):
        await create_dev_patient(uuid.UUID(org), None, None, settings=production)
    enabled = make_settings(
        database_url, OCULAR_ENV="production", log_format="json", patient_link_cli_enabled=True
    )
    code, report = await link_study_patient(
        uuid.UUID(org), outcome.study_id, target, "x", "tester", settings=enabled
    )
    assert (code, report["status"]) == (0, "already_linked")  # same domain service


def test_cli_main_dispatches_patient_commands(
    database_url: str,
    db: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Through main(), as `python -m app.cli` runs it (not only the coroutines)."""
    from app import cli
    from app.core.config import get_settings

    org = str(uuid.uuid4())
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("OCULAR_ENV", "test")
    monkeypatch.setenv("LOG_FORMAT", "json")
    get_settings.cache_clear()
    try:
        assert cli.main(["create-dev-patient", "--org-id", org, "--mrn", "LAB-MAIN"]) == 0
        created = json.loads(capsys.readouterr().out)
        assert (created["status"], created["organization_id"]) == ("created", org)
        missing_study = str(uuid.uuid4())
        argv = ["link-study-patient", missing_study, "--org-id", org]
        argv += ["--patient-id", created["patient_id"], "--reason", "e2e", "--actor", "t"]
        assert cli.main(argv) == 3
        assert json.loads(capsys.readouterr().out)["code"] == "NOT_FOUND"
    finally:
        get_settings.cache_clear()


# ------------------------------------------------------------ PATIENT_MATCHING_ENABLED


@pytest.mark.parametrize(("enabled", "expected"), [(False, "UNMATCHED"), (True, "MATCHED")])
async def test_matching_flag_controls_automatic_association(
    restricted_sessions: async_sessionmaker[AsyncSession],  # noqa: F811
    seed: Seeder,
    tmp_path: Path,
    database_url: str,
    enabled: bool,
    expected: str,
) -> None:
    """Opt-in: even an exact, unique PatientID ↔ MRN stays UNMATCHED unless enabled."""
    assert make_settings(database_url).patient_matching_enabled is False  # fail-safe default
    org = await seed.organization("A")
    target = await patient(seed, org, mrn="EXACT-1")
    path = tmp_path / "exact.dcm"
    write_test_dicom(path)
    ds = pydicom.dcmread(path)
    ds.PatientID = "EXACT-1"
    del ds.IssuerOfPatientID
    ds.save_as(path)

    settings = make_settings(database_url, patient_matching_enabled=enabled)
    service = DicomIngestionService(
        restricted_sessions,
        LocalFilesystemStorageProvider(tmp_path / "objects"),
        candidate_provider=candidate_provider(settings, restricted_sessions),
    )
    outcome = await service.ingest_file(path, uuid.UUID(org))
    [row] = await seed.fetch("SELECT patient_id, status, match_result FROM imaging_studies")
    assert (outcome.match_outcome, row["match_result"]) == (expected, expected)
    assert row["patient_id"] == (target if enabled else None)
    assert row["status"] == ("matched" if enabled else "unmatched")


# ------------------------------------------------------------ migration 0007


async def test_migration_0007_reuses_an_existing_patients_table(
    db: AsyncEngine, seed: Seeder
) -> None:
    """An existing patients table (other shape, rows) is kept: no parallel table."""
    org = await seed.organization("keep")
    async with db.begin() as conn:
        await conn.execute(text("DROP SCHEMA IF EXISTS audit0007 CASCADE"))
        await conn.execute(text("CREATE SCHEMA audit0007"))
        await conn.execute(
            text(
                "CREATE TABLE audit0007.patients (id uuid PRIMARY KEY, organization_id uuid,"
                " name text NOT NULL, medical_record_number text, dob text, sex text,"
                " legacy_column text)"
            )
        )
        await conn.execute(
            text(
                "INSERT INTO audit0007.patients VALUES"
                " (gen_random_uuid(), :org, 'KEEP (FICTITIOUS)', 'M-1', '1980-02-03', 'F', 'x')"
            ),
            {"org": org},
        )
    try:
        for _ in range(2):  # idempotent
            async with db.begin() as conn:
                await conn.execute(text("SET LOCAL search_path TO audit0007, public"))
                for statement in patient_migration.STATEMENTS:
                    await conn.execute(text(statement))
        tables = await seed.fetch("SELECT schemaname FROM pg_tables WHERE tablename = 'patients'")
        assert sorted(t["schemaname"] for t in tables) == ["audit0007", "public"]
        columns = await seed.fetch(
            "SELECT column_name, data_type FROM information_schema.columns"
            " WHERE table_schema = 'audit0007' AND table_name = 'patients'"
        )
        shape = {c["column_name"]: c["data_type"] for c in columns}
        assert shape["dob"] == "text" and "legacy_column" in shape and "email" not in shape
        assert await seed.fetch("SELECT name, dob FROM audit0007.patients") == [
            {"name": "KEEP (FICTITIOUS)", "dob": "1980-02-03"}
        ]
        indexes = await seed.fetch(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'audit0007'"
            " AND indexname = 'ix_patients_org_mrn'"
        )
        assert len(indexes) == 1
        assert _as_date("1980-02-03") == date(1980, 2, 3) and _as_date("unknown") is None

        # an existing table without a required column makes the migration fail (rollback)
        async with db.begin() as conn:
            await conn.execute(text("ALTER TABLE audit0007.patients DROP COLUMN sex"))
        with pytest.raises(DBAPIError):
            async with db.begin() as conn:
                await conn.execute(text("SET LOCAL search_path TO audit0007, public"))
                for statement in patient_migration.STATEMENTS:
                    await conn.execute(text(statement))
    finally:
        async with db.begin() as conn:
            await conn.execute(text("DROP SCHEMA IF EXISTS audit0007 CASCADE"))
