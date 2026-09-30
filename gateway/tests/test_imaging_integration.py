"""End-to-end against the real Local Lab backends: PostgreSQL + MinIO (S3).

generate synthetic DICOM → ingest → object stored → Study/Series/Instance
→ read DB → verify object → verify SHA-256 → retry same DICOM → no duplicate
→ same SOP, different content → explicit conflict, original untouched.
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.dicom.synthetic import SyntheticUids, write_test_dicom
from app.domain.errors import DicomInstanceConflict
from app.services.dicom_ingestion import DicomIngestionService
from app.services.imaging_query import get_study_tree
from app.storage.s3 import S3StorageProvider
from tests.conftest import Seeder
from tests.imaging_support import count, event_types


@pytest.fixture
async def sessions(
    database_url: str, db: AsyncEngine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(database_url, pool_size=20, max_overflow=10)
    yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    await engine.dispose()


async def test_full_pipeline_postgres_and_minio(
    sessions: async_sessionmaker[AsyncSession],
    s3_storage: S3StorageProvider,
    seed: Seeder,
    tmp_path: Path,
) -> None:
    org = uuid.UUID(await seed.organization("Clínica Integração"))
    service = DicomIngestionService(sessions, s3_storage, verify_readback=True)

    # 1. synthetic DICOM
    sample = tmp_path / "sample.dcm"
    write_test_dicom(sample, frames=2)
    original = sample.read_bytes()
    expected_sha = hashlib.sha256(original).hexdigest()

    # 2. ingest
    outcome = await service.ingest_file(sample, org)
    assert outcome.status == "stored" and outcome.sha256 == expected_sha
    assert outcome.storage_provider == "s3" and outcome.storage_bucket == s3_storage.bucket

    # 3. DB: Study → Series → Instance
    async with sessions() as session:
        tree = await get_study_tree(session, org, outcome.study_id, storage=s3_storage)
        await session.commit()
    assert tree is not None
    assert tree.study.study_instance_uid == outcome.study_instance_uid
    assert tree.study.status == "unmatched" and tree.study.patient_id is None
    assert [s.series_instance_uid for s in tree.series] == [outcome.series_instance_uid]
    [instance] = tree.instances
    assert instance.sop_instance_uid == outcome.sop_instance_uid
    assert instance.number_of_frames == 2
    assert instance.sha256 == expected_sha and instance.size_bytes == len(original)
    assert instance.storage_status == "stored"
    assert instance.storage_provider == "s3" and instance.storage_bucket == s3_storage.bucket
    assert tree.verification[instance.id] == {"object_exists": True, "sha256_matches": True}

    # 4. object in MinIO: exists, server-side SHA-256, byte-identical
    head = await s3_storage.head(outcome.storage_key)
    assert head is not None and head.checksum_sha256 == expected_sha
    assert head.size_bytes == len(original)
    body = s3_storage._client.get_object(  # type: ignore[attr-defined]
        Bucket=s3_storage.bucket, Key=outcome.storage_key
    )["Body"].read()
    assert body == original

    # 5. retry the same DICOM → idempotent, no duplicate anywhere
    events_before = await event_types(seed, org)
    replay = await service.ingest_file(sample, org)
    assert replay.duplicated and replay.instance_id == outcome.instance_id
    for table in ("imaging_studies", "imaging_series", "imaging_instances", "processing_jobs"):
        assert await count(seed, table, org) == 1, table
    assert await event_types(seed, org) == events_before
    listed = s3_storage._client.list_objects_v2(  # type: ignore[attr-defined]
        Bucket=s3_storage.bucket, Prefix=f"organizations/{org}/"
    )
    assert [o["Key"] for o in listed.get("Contents", [])] == [outcome.storage_key]

    # 6. same SOPInstanceUID, different content → explicit conflict, nothing overwritten
    tampered = tmp_path / "tampered.dcm"
    write_test_dicom(tampered, uids=SyntheticUids.from_file(sample), frames=2, pixel_seed=11)
    with pytest.raises(DicomInstanceConflict):
        await service.ingest_file(tampered, org)
    assert await s3_storage.read_sha256(outcome.storage_key) == expected_sha
    assert await count(seed, "imaging_instances", org) == 1
    assert (await event_types(seed, org)).count("imaging.instance.conflict") == 1


async def test_concurrent_ingestion_against_minio(
    sessions: async_sessionmaker[AsyncSession],
    s3_storage: S3StorageProvider,
    seed: Seeder,
    tmp_path: Path,
) -> None:
    org = uuid.UUID(await seed.organization("Clínica Concorrência"))
    sample = tmp_path / "c.dcm"
    write_test_dicom(sample)
    outcomes = await asyncio.gather(
        *(DicomIngestionService(sessions, s3_storage).ingest_file(sample, org) for _ in range(8))
    )
    assert [o.status for o in outcomes].count("stored") == 1
    assert len({o.storage_key for o in outcomes}) == 1
    assert await count(seed, "imaging_instances", org) == 1
    assert await count(seed, "processing_jobs", org) == 1
    listed = s3_storage._client.list_objects_v2(  # type: ignore[attr-defined]
        Bucket=s3_storage.bucket, Prefix=f"organizations/{org}/"
    )
    assert len(listed.get("Contents", [])) == 1
