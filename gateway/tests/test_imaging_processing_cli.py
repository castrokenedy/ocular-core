"""CLI: process-pending-imaging, process-instance, show-derivatives, worker-status;
migration 0006 schema/grants."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app import cli
from app.dicom.synthetic import write_test_dicom
from app.services.dicom_ingestion import DicomIngestionService
from app.storage import LocalFilesystemStorageProvider
from tests.conftest import Seeder, make_settings
from tests.imaging_support import SYNTHETIC_PHI


async def _ingest(database_url: str, tmp_path: Path, org: str) -> uuid.UUID:
    engine = create_async_engine(database_url)
    try:
        path = tmp_path / f"{uuid.uuid4()}.dcm"
        write_test_dicom(path)
        outcome = await DicomIngestionService(
            async_sessionmaker(engine, expire_on_commit=False),
            LocalFilesystemStorageProvider(tmp_path / "objects"),
        ).ingest_file(path, uuid.UUID(org))
        return outcome.instance_id
    finally:
        await engine.dispose()


async def test_cli_backfill_process_and_show(
    database_url: str, db: AsyncEngine, seed: Seeder, tmp_path: Path
) -> None:
    settings = make_settings(database_url, storage_local_root=str(tmp_path / "objects"))
    org = await seed.organization()
    instance_id = await _ingest(database_url, tmp_path, org)
    await seed.execute("DELETE FROM processing_jobs")

    code, report = await cli.process_pending_imaging(None, settings=settings)
    assert code == 0 and report == {"jobs_created": 1, "pipeline_version": 1}
    assert (await cli.process_pending_imaging(None, settings=settings))[1]["jobs_created"] == 0

    code, report = await cli.process_instance(instance_id, settings=settings)
    assert code == 0 and report["status"] == "READY" and report["derivatives_created"] == 2
    code, again = await cli.process_instance(instance_id, settings=settings)
    assert again["derivatives_created"] == 0  # idempotent

    code, shown = await cli.show_derivatives(instance_id, settings=settings)
    assert code == 0 and shown["processing_status"] == "READY"
    assert {d["type"] for d in shown["derivatives"]} == {"THUMBNAIL", "PREVIEW"}
    text = json.dumps(shown)
    assert "X-Amz" not in text
    for phi in SYNTHETIC_PHI:
        assert phi not in text
    assert (await cli.show_derivatives(uuid.uuid4(), settings=settings))[0] == 1
    assert (await cli.process_instance(uuid.uuid4(), settings=settings))[0] == 1


def test_cli_worker_status_main_prints_json(
    database_url: str,
    db: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import asyncio

    from sqlalchemy import text

    from app.core.config import get_settings

    async def beat() -> None:
        engine = create_async_engine(database_url)  # own engine: main() runs its own loop
        try:
            async with engine.begin() as conn:
                await conn.execute(
                    text(
                        "INSERT INTO imaging_workers (worker_id, hostname, pipeline_version) "
                        "VALUES ('main-w', 'h', 1) ON CONFLICT (worker_id) DO NOTHING"
                    )
                )
        finally:
            await engine.dispose()

    asyncio.run(beat())
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("OCULAR_ENV", "test")
    monkeypatch.setenv("LOG_FORMAT", "json")
    get_settings.cache_clear()
    try:
        assert cli.main(["worker-status"]) == 0
    finally:
        get_settings.cache_clear()
    workers = json.loads(capsys.readouterr().out)["workers"]
    assert any(w["worker_id"] == "main-w" and w["last_heartbeat_at"] for w in workers)


async def test_cli_worker_status(database_url: str, db: AsyncEngine, seed: Seeder) -> None:
    await seed.execute(
        "INSERT INTO imaging_workers (worker_id, hostname, pipeline_version) "
        "VALUES ('cli-w', 'h', 1) ON CONFLICT (worker_id) DO UPDATE SET last_heartbeat_at = now()"
    )
    code, report = await cli.worker_status(settings=make_settings(database_url))
    assert code == 0 and any(w["worker_id"] == "cli-w" for w in report["workers"])


async def test_processing_cli_refuses_production(database_url: str) -> None:
    prod = make_settings(database_url, OCULAR_ENV="production", log_format="json")
    with pytest.raises(SystemExit):
        await cli.process_pending_imaging(None, settings=prod)
    with pytest.raises(SystemExit):
        await cli.process_instance(uuid.uuid4(), settings=prod)


async def test_migration_0006_schema(seed: Seeder) -> None:
    indexes = {
        r["indexname"]: r["indexdef"]
        for r in await seed.fetch(
            "SELECT indexname, indexdef FROM pg_indexes "
            "WHERE tablename IN ('imaging_derivatives', 'processing_jobs')"
        )
    }
    assert "COALESCE(frame_index, '-1'::integer)" in indexes["ux_imaging_derivatives_provenance"]
    assert "WHERE (entity_type = 'imaging_instance'::text)" in indexes["ux_processing_jobs_imaging"]
    grants = {
        (g["table_name"], g["privilege_type"])
        for g in await seed.fetch(
            "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
            "WHERE grantee = 'ocular_worker'"
        )
    }
    assert ("imaging_derivatives", "INSERT") in grants
    assert not any(p in {"DELETE", "TRUNCATE"} for _t, p in grants)


async def test_dev_viewer_token_is_accepted_by_the_viewer_api(
    database_url: str, db: AsyncEngine, seed: Seeder
) -> None:
    import httpx

    from app.main import create_app

    secret = "test_only_hs256_secret_with_at_least_32_chars"
    settings = make_settings(
        database_url,
        admin_jwt_issuer="http://lab.test/auth",
        admin_jwt_hs256_secret=secret,
        admin_jwt_algorithms="HS256",
    )
    org = uuid.UUID(await seed.organization())
    code, report = await cli.create_dev_viewer_token(org, "clinician", 1, settings=settings)
    assert code == 0 and report["organization_id"] == str(org)
    members = await seed.fetch(
        "SELECT role FROM org_members WHERE user_id = :u", u=report["user_id"]
    )
    assert members == [{"role": "clinician"}]
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gw") as c,
    ):
        r = await c.get(
            f"/api/v1/imaging/studies/{uuid.uuid4()}",
            headers={"Authorization": f"Bearer {report['token']}"},
        )
    assert r.status_code == 404  # authenticated + authorized; the study simply does not exist
    with pytest.raises(SystemExit):
        await cli.create_dev_viewer_token(org, "clinician", 1, settings=make_settings(database_url))
    prod = make_settings(
        database_url,
        OCULAR_ENV="production",
        log_format="json",
        admin_jwt_issuer="http://x",
        admin_jwt_hs256_secret=secret,
    )
    with pytest.raises(SystemExit):
        await cli.create_dev_viewer_token(org, "clinician", 1, settings=prod)
