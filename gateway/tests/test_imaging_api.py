"""GET /api/v1/admin/imaging/studies/{id}: tenant-scoped, PHI-free read of the persisted tree."""

from __future__ import annotations

import uuid
from pathlib import Path

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.dicom.synthetic import write_test_dicom
from app.services.dicom_ingestion import DicomIngestionService, IngestionOutcome
from app.storage import LocalFilesystemStorageProvider
from tests.conftest import Seeder
from tests.imaging_support import assert_no_phi
from tests.test_admin_api import admin, admin_client, bearer, make_jwt  # noqa: F401
from tests.test_auth import assert_error

URL = "/api/v1/admin/imaging/studies"


async def _ingest(database_url: str, organization_id: str, tmp_path: Path) -> IngestionOutcome:
    path = tmp_path / f"{uuid.uuid4()}.dcm"
    write_test_dicom(path)
    engine = create_async_engine(database_url)
    try:
        service = DicomIngestionService(
            async_sessionmaker(engine, expire_on_commit=False),
            LocalFilesystemStorageProvider(tmp_path / "objects"),
        )
        return await service.ingest_file(path, uuid.UUID(organization_id))
    finally:
        await engine.dispose()


async def test_admin_reads_the_persisted_study_tree(
    admin_client: httpx.AsyncClient,  # noqa: F811
    admin: dict[str, str],  # noqa: F811
    database_url: str,
    tmp_path: Path,
) -> None:
    outcome = await _ingest(database_url, admin["org"], tmp_path)
    r = await admin_client.get(f"{URL}/{outcome.study_id}", headers=bearer(admin["token"]))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["study"]["id"] == str(outcome.study_id)
    assert body["study"]["instance_count"] == 1
    instance = body["series"][0]["instances"][0]
    assert instance["sop_instance_uid"] == outcome.sop_instance_uid
    assert instance["sha256"] == outcome.sha256
    assert instance["storage"]["key"] == outcome.storage_key
    assert_no_phi(r.text)


async def test_other_organization_study_is_not_found(
    admin_client: httpx.AsyncClient,  # noqa: F811
    admin: dict[str, str],  # noqa: F811
    seed: Seeder,
    database_url: str,
    tmp_path: Path,
) -> None:
    other_org = await seed.organization("Outra clínica")
    foreign = await _ingest(database_url, other_org, tmp_path)
    for study_id in (str(foreign.study_id), str(uuid.uuid4()), "not-a-uuid"):
        r = await admin_client.get(f"{URL}/{study_id}", headers=bearer(admin["token"]))
        assert_error(r, 404, "NOT_FOUND")


async def test_requires_admin_authentication(admin_client: httpx.AsyncClient) -> None:  # noqa: F811
    r = await admin_client.get(f"{URL}/{uuid.uuid4()}")
    assert_error(r, 401, "UNAUTHENTICATED")
    r = await admin_client.get(f"{URL}/{uuid.uuid4()}", headers=bearer(make_jwt(str(uuid.uuid4()))))
    assert_error(r, 403, "FORBIDDEN")  # valid JWT, no membership
