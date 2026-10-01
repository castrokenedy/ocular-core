"""Imaging worker + ImagingProcessingService against real PostgreSQL (local storage).

Covers: automatic job creation, claim exclusivity under concurrency, crash recovery
(lease expiry), retry/backoff, failure isolation, derivative idempotency and
versioning, provenance/checksums, backfill, events without duplicates, the
least-privilege worker role (RLS), and PHI/URL-free logs.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import logging
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.logging import JsonFormatter
from app.dicom.synthetic import write_test_dicom
from app.imaging.pipeline import ImagingPipeline
from app.services.dicom_ingestion import DicomIngestionService, IngestionOutcome
from app.services.imaging_processing import ImagingProcessingService
from app.storage import LocalFilesystemStorageProvider
from app.workers.imaging_worker import ImagingWorker, WorkerConfig
from app.workers.queue import PostgresJobQueue, enqueue_missing_imaging_jobs
from tests import imaging_fixtures as fx
from tests.conftest import Seeder
from tests.imaging_support import SYNTHETIC_PHI, SpyStorage, count

FAST = WorkerConfig(
    poll_seconds=0.05,
    lease_seconds=60,
    heartbeat_seconds=0.01,
    retry_base_seconds=0.01,
    retry_max_seconds=0.02,
)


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
async def org(seed: Seeder) -> uuid.UUID:
    return uuid.UUID(await seed.organization("Clínica Worker"))


async def ingest(
    sessions: async_sessionmaker[AsyncSession], storage: Any, org: uuid.UUID, path: Path
) -> IngestionOutcome:
    return await DicomIngestionService(sessions, storage).ingest_file(path, org)


def worker(
    sessions: async_sessionmaker[AsyncSession],
    storage: Any,
    pipeline: ImagingPipeline | None = None,
    **kw: Any,
) -> ImagingWorker:
    return ImagingWorker(
        sessions,
        PostgresJobQueue(sessions),
        ImagingProcessingService(sessions, storage, pipeline),
        FAST,
        **kw,
    )


def sample(tmp_path: Path, name: str = "a.dcm", **kw: Any) -> Path:
    path = tmp_path / "in" / name
    path.parent.mkdir(exist_ok=True)
    write_test_dicom(path, rows=120, columns=200, **kw)
    return path


async def job_rows(seed: Seeder) -> list[dict[str, Any]]:
    return await seed.fetch(
        "SELECT id, status, attempts, worker_id, last_error_code, pipeline_version, "
        "next_attempt_at FROM processing_jobs WHERE entity_type = 'imaging_instance'"
    )


async def events(seed: Seeder, prefix: str = "imaging.") -> list[str]:
    rows = await seed.fetch(
        "SELECT event_type FROM event_log WHERE event_type LIKE :p ORDER BY occurred_at",
        p=prefix + "%",
    )
    return [r["event_type"] for r in rows]


# ------------------------------------------------------------ happy path


async def test_stored_instance_is_processed_into_versioned_derivatives(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    outcome = await ingest(sessions, storage, org, sample(tmp_path))
    [job] = await job_rows(seed)  # automatic trigger, no manual action
    assert job["status"] == "queued" and job["pipeline_version"] == 1

    original_before = storage._path(outcome.storage_key).read_bytes()
    assert await worker(sessions, storage).run_once() is True

    [job] = await job_rows(seed)
    assert job["status"] == "succeeded" and job["attempts"] == 1
    inst = (await seed.fetch("SELECT * FROM imaging_instances"))[0]
    assert inst["processing_status"] == "READY"
    assert inst["processing_classification"] == "RENDERABLE_2D"
    assert inst["processing_pipeline_version"] == 1
    assert inst["processing_metadata"]["imaging"]["manufacturer"] == "OCULAR-SYNTHETIC"
    assert inst["sha256"] == outcome.sha256  # source checksum untouched
    assert storage._path(outcome.storage_key).read_bytes() == original_before  # original intact

    derivs = await seed.fetch("SELECT * FROM imaging_derivatives ORDER BY derivative_type")
    assert [d["derivative_type"] for d in derivs] == ["PREVIEW", "THUMBNAIL"]
    for d in derivs:
        assert d["source_sha256"] == outcome.sha256
        assert d["pipeline_name"] == "ocular-imaging" and d["pipeline_version"] == 1
        assert d["renderer_version"] == 1 and d["mime_type"] == "image/webp"
        data = storage._path(d["storage_key"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == d["derivative_sha256"] != outcome.sha256
        assert Image.open(io.BytesIO(data)).size == (d["width"], d["height"])
        assert d["storage_key"].startswith(
            f"organizations/{org}/studies/{outcome.study_id}/series/{outcome.series_id}"
            f"/instances/{outcome.instance_id}/derivatives/ocular-imaging-p1-r1/"
        )
        for phi in SYNTHETIC_PHI:
            assert phi not in d["storage_key"]
    assert (await events(seed))[-4:] == [
        "imaging.processing.started",
        "imaging.derivative.created",
        "imaging.derivative.created",
        "imaging.processing.completed",
    ]


async def test_reprocessing_is_idempotent(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    path = sample(tmp_path)
    outcome = await ingest(sessions, storage, org, path)
    await worker(sessions, storage).run_once()
    before = await events(seed)
    service = ImagingProcessingService(sessions, storage)
    again = await service.process_instance(org, outcome.instance_id)
    assert again.derivatives_created == 0
    assert await count(seed, "imaging_derivatives") == 2
    assert await events(seed) == before  # no duplicated events
    # replaying the ingestion does not create another job either
    await ingest(sessions, storage, org, path)
    assert len(await job_rows(seed)) == 1


@pytest.mark.parametrize("change", ["pipeline", "renderer"])
async def test_new_pipeline_or_renderer_version_creates_new_derivatives(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
    change: str,
) -> None:
    outcome = await ingest(sessions, storage, org, sample(tmp_path))
    await ImagingProcessingService(sessions, storage).process_instance(org, outcome.instance_id)
    v2 = ImagingPipeline(version=2) if change == "pipeline" else ImagingPipeline(renderer_version=2)
    result = await ImagingProcessingService(sessions, storage, v2).process_instance(
        org, outcome.instance_id
    )
    assert result.derivatives_created == 2
    rows = await seed.fetch(
        "SELECT pipeline_version, renderer_version, storage_key FROM imaging_derivatives"
    )
    assert len(rows) == 4 and len({r["storage_key"] for r in rows}) == 4  # old ones kept
    versions = {(r["pipeline_version"], r["renderer_version"]) for r in rows}
    assert versions == ({(1, 1), (2, 1)} if change == "pipeline" else {(1, 1), (1, 2)})


async def test_database_enforces_derivative_uniqueness(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
    db: AsyncEngine,
) -> None:
    outcome = await ingest(sessions, storage, org, sample(tmp_path))
    service = ImagingProcessingService(sessions, storage)
    results = await asyncio.gather(
        *(service.process_instance(org, outcome.instance_id) for _ in range(5))
    )
    assert sum(r.derivatives_created for r in results) == 2
    assert await count(seed, "imaging_derivatives") == 2
    with pytest.raises(Exception, match="ux_imaging_derivatives"):
        async with db.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO imaging_derivatives (organization_id, instance_id, study_id, "
                    "series_id, derivative_type, mime_type, storage_key, storage_provider, "
                    "source_sha256, derivative_sha256, pipeline_name, pipeline_version, "
                    "renderer_version) SELECT organization_id, instance_id, study_id, series_id, "
                    "derivative_type, mime_type, storage_key || '-x', storage_provider, "
                    "source_sha256, derivative_sha256, pipeline_name, pipeline_version, "
                    "renderer_version FROM imaging_derivatives LIMIT 1"
                )
            )


# ------------------------------------------------------------ queue semantics


async def test_concurrent_workers_never_claim_the_same_job(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    for n in range(6):
        await ingest(sessions, storage, org, sample(tmp_path, f"{n}.dcm"))
    queue = PostgresJobQueue(sessions)
    claims = await asyncio.gather(*(queue.claim(f"w{n}", 60) for n in range(20)))
    claimed = [c for c in claims if c is not None]
    assert len(claimed) == 6 and len({c.id for c in claimed}) == 6
    rows = await job_rows(seed)
    assert all(r["status"] == "running" and r["attempts"] == 1 for r in rows)


async def test_crashed_worker_job_is_recovered_after_lease_expiry(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    await ingest(sessions, storage, org, sample(tmp_path))
    queue = PostgresJobQueue(sessions)
    dead = await queue.claim("dead-worker", lease_seconds=1)  # then the process "dies"
    assert dead is not None
    assert await queue.claim("other", 60) is None  # lease still valid: not claimable
    await seed.execute("UPDATE processing_jobs SET lease_expires_at = now() - interval '1 second'")
    assert await worker(sessions, storage, worker_id="rescuer").run_once() is True
    [job] = await job_rows(seed)
    assert job["status"] == "succeeded" and job["attempts"] == 2 and job["worker_id"] == "rescuer"
    assert await queue.complete(dead.id, "dead-worker") is False  # lost lease: cannot overwrite
    assert await count(seed, "imaging_derivatives") == 2


async def test_storage_failure_is_retried_with_backoff(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    await ingest(sessions, storage, org, sample(tmp_path))
    flaky = SpyStorage(storage, fail_puts=1)
    w = worker(sessions, flaky)
    await w.run_once()
    [job] = await job_rows(seed)
    assert job["status"] == "retrying" and job["last_error_code"] == "STORAGE_UNAVAILABLE"
    assert job["next_attempt_at"] is not None
    await asyncio.sleep(0.05)
    await w.run_once()
    [job] = await job_rows(seed)
    assert job["status"] == "succeeded" and job["attempts"] == 2
    assert "delete" not in flaky.calls


async def test_database_failure_during_finish_is_recovered(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await ingest(sessions, storage, org, sample(tmp_path))
    w = worker(sessions, storage)
    real_finish = w.service._finish

    async def db_down(*args: Any, **kwargs: Any) -> Any:
        raise ConnectionError("database went away")

    monkeypatch.setattr(w.service, "_finish", db_down)
    await w.run_once()
    [job] = await job_rows(seed)
    assert job["status"] == "retrying" and job["last_error_code"] == "DATABASE_UNAVAILABLE"
    assert await count(seed, "imaging_derivatives") == 0  # objects may exist; rows do not
    monkeypatch.setattr(w.service, "_finish", real_finish)
    await asyncio.sleep(0.05)
    await w.run_once()  # same deterministic keys: put is idempotent, rows inserted once
    assert (await job_rows(seed))[0]["status"] == "succeeded"
    assert await count(seed, "imaging_derivatives") == 2


async def test_failure_isolation(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    good_a = await ingest(sessions, storage, org, sample(tmp_path, "a.dcm"))
    corrupt_path = fx.grayscale(
        tmp_path / "in" / "c.dcm", __import__("numpy").zeros((64, 64), dtype="uint8")
    )
    import pydicom

    ds = pydicom.dcmread(corrupt_path)
    ds.PixelData = ds.PixelData[:10]
    ds.save_as(corrupt_path)
    bad = await ingest(sessions, storage, org, corrupt_path)
    doc = await ingest(sessions, storage, org, fx.pdf(tmp_path / "in" / "d.dcm"))
    good_b = await ingest(sessions, storage, org, sample(tmp_path, "b.dcm"))

    stats = await worker(sessions, storage).run(max_jobs=4)
    assert stats.processed == 4
    status = {
        r["id"]: (r["processing_status"], r["processing_error_code"])
        for r in await seed.fetch(
            "SELECT id, processing_status, processing_error_code FROM imaging_instances"
        )
    }
    assert status[good_a.instance_id] == ("READY", None)
    assert status[good_b.instance_id] == ("READY", None)
    assert status[bad.instance_id] == ("FAILED", "DECODE_FAILED")
    assert status[doc.instance_id] == ("UNSUPPORTED", "DOCUMENT_NOT_RENDERED")
    jobs = {r["status"] for r in await job_rows(seed)}
    assert jobs == {"succeeded", "failed"}
    # the failed instance is intact and its original is still readable
    stored = await storage.read_sha256(bad.storage_key)
    assert stored == bad.sha256
    assert "imaging.processing.failed" in await events(seed)
    assert "imaging.processing.unsupported" in await events(seed)


async def test_source_checksum_mismatch_never_renders(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    outcome = await ingest(sessions, storage, org, sample(tmp_path))
    await seed.execute("UPDATE imaging_instances SET sha256 = :x", x="0" * 64)
    await worker(sessions, storage).run_once()
    inst = (
        await seed.fetch("SELECT processing_status, processing_error_code FROM imaging_instances")
    )[0]
    assert inst == {
        "processing_status": "FAILED",
        "processing_error_code": "SOURCE_CHECKSUM_MISMATCH",
    }
    assert await count(seed, "imaging_derivatives") == 0
    assert outcome.status == "stored"


async def test_attempts_exhausted_fail_the_job(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    await ingest(sessions, storage, org, sample(tmp_path))
    await seed.execute(
        "UPDATE processing_jobs SET attempts = max_attempts WHERE entity_type = 'imaging_instance'"
    )
    await worker(sessions, storage).run_once()
    [job] = await job_rows(seed)
    assert job["status"] == "failed" and job["last_error_code"] == "MAX_ATTEMPTS_EXCEEDED"


# ------------------------------------------------------------ backfill / heartbeat


async def test_backfill_enqueues_missing_jobs_once(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    for n in range(3):
        await ingest(sessions, storage, org, sample(tmp_path, f"{n}.dcm"))
    await seed.execute("DELETE FROM processing_jobs")  # instances from before the worker existed
    async with sessions() as session:
        created = await asyncio.gather(
            *(
                enqueue_missing_imaging_jobs(session, pipeline_version=1, max_attempts=5)
                for _ in range(1)
            )
        )
        await session.commit()
    async with sessions() as session:
        again = await enqueue_missing_imaging_jobs(session, pipeline_version=1, max_attempts=5)
        await session.commit()
    assert created == [3] and again == 0
    assert len(await job_rows(seed)) == 3
    stats = await worker(sessions, storage).run(max_jobs=3)
    assert stats.succeeded == 3 and await count(seed, "imaging_derivatives") == 6


async def test_worker_heartbeat_registry(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
) -> None:
    w = worker(sessions, storage, worker_id="hb-worker")
    await w.run(max_jobs=0)
    [row] = await seed.fetch(
        "SELECT worker_id, status, pipeline_version FROM imaging_workers "
        "WHERE worker_id = 'hb-worker'"
    )
    assert row == {"worker_id": "hb-worker", "status": "stopped", "pipeline_version": 1}


# ------------------------------------------------------------ logs / RLS


async def test_logs_have_ids_but_no_phi(
    sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    org: uuid.UUID,
    tmp_path: Path,
) -> None:
    lines: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            lines.append(self.format(record))

    handler = Capture()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    level = root.level
    root.setLevel(logging.INFO)
    try:
        outcome = await ingest(sessions, storage, org, sample(tmp_path))
        await worker(sessions, storage, worker_id="log-worker").run(max_jobs=1)
    finally:
        root.removeHandler(handler)
        root.setLevel(level)
    text_ = "\n".join(lines)
    for phi in SYNTHETIC_PHI:
        assert phi not in text_
    finished = next(json.loads(line) for line in lines if "imaging.processing.finished" in line)
    assert finished["instance_id"] == str(outcome.instance_id)
    assert finished["study_id"] == str(outcome.study_id)
    assert finished["worker_id"] == "log-worker" and finished["pipeline_version"] == 1
    assert finished["job_id"] and finished["correlation_id"] == outcome.correlation_id


WORKER_LOGIN = "ocular_worker_app_test"


@pytest.fixture
async def worker_sessions(
    database_url: str, db: AsyncEngine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    async with db.begin() as conn:
        await conn.execute(
            text(f"""
            DO $$ BEGIN
              IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{WORKER_LOGIN}') THEN
                CREATE ROLE {WORKER_LOGIN} LOGIN PASSWORD 'wk_local_test_only'
                  NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
              END IF;
            END $$""")
        )
        await conn.execute(text(f"GRANT ocular_worker TO {WORKER_LOGIN}"))
        await conn.execute(
            text(f"GRANT CONNECT ON DATABASE {make_url(database_url).database} TO {WORKER_LOGIN}")
        )
    url = make_url(database_url).set(username=WORKER_LOGIN, password="wk_local_test_only")
    engine = create_async_engine(url)
    yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    await engine.dispose()


async def test_worker_runs_as_least_privilege_role(
    sessions: async_sessionmaker[AsyncSession],
    worker_sessions: async_sessionmaker[AsyncSession],
    storage: LocalFilesystemStorageProvider,
    seed: Seeder,
    tmp_path: Path,
) -> None:
    org_a = uuid.UUID(await seed.organization("A"))
    org_b = uuid.UUID(await seed.organization("B"))
    await ingest(sessions, storage, org_a, sample(tmp_path, "a.dcm"))
    await ingest(sessions, storage, org_b, sample(tmp_path, "b.dcm"))
    stats = await worker(worker_sessions, storage).run(max_jobs=2)
    assert stats.succeeded == 2
    assert await count(seed, "imaging_derivatives") == 4
    async with worker_sessions() as session:
        await session.execute(
            text("SELECT set_config('app.organization_id', :v, true)"), {"v": str(org_a)}
        )
        visible = (
            await session.execute(text("SELECT organization_id FROM imaging_derivatives"))
        ).all()
        assert {r[0] for r in visible} == {org_a}  # RLS: never another tenant's derivatives
        await session.rollback()
        with pytest.raises(Exception, match="permission denied"):
            await session.execute(text("DELETE FROM imaging_derivatives"))
