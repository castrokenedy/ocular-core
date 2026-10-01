"""POST /api/v1/ingestion/dicom-instances — the Connector → Gateway protocol."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from app.dicom.synthetic import SyntheticUids, write_test_dicom
from app.domain.connectors.scopes import Scope, format_scopes
from app.main import create_app
from tests.conftest import Seeder, make_settings
from tests.imaging_support import assert_no_phi, count
from tests.test_auth import assert_error

URL = "/api/v1/ingestion/dicom-instances"


@pytest.fixture
async def upload_client(
    database_url: str, db: AsyncEngine, tmp_path: Path
) -> AsyncIterator[httpx.AsyncClient]:
    settings = make_settings(
        database_url,
        storage_local_root=str(tmp_path / "objects"),
        max_dicom_upload_bytes=64 * 1024,
    )
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://gw") as c:
            yield c


def dicom(tmp_path: Path, name: str = "a.dcm", **kwargs: object) -> tuple[bytes, str]:
    path = tmp_path / name
    write_test_dicom(path, **kwargs)  # type: ignore[arg-type]
    data = path.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def headers(token_auth: dict[str, str], sha: str, **extra: str) -> dict[str, str]:
    return {**token_auth, "Content-Type": "application/dicom", "X-Content-SHA256": sha, **extra}


async def test_upload_stores_then_replays(
    upload_client: httpx.AsyncClient, seed: Seeder, tmp_path: Path
) -> None:
    c = await seed.connector(scope=format_scopes(frozenset(Scope)))
    data, sha = dicom(tmp_path)
    first = await upload_client.post(
        URL, content=data, headers=headers(c.auth, sha, **{"X-Correlation-ID": "item-1"})
    )
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["status"] == "stored" and body["duplicated"] is False
    assert body["sha256"] == sha and body["organizationId"] == c.organization_id
    assert first.headers["x-correlation-id"] == "item-1"
    assert_no_phi(first.text)
    study = (await seed.fetch("SELECT metadata FROM imaging_studies"))[0]["metadata"]
    assert study["connector_id"] == c.connector_id  # identity from the credential
    job = (await seed.fetch("SELECT correlation_id FROM processing_jobs"))[0]
    assert job["correlation_id"] == "item-1"

    replay = await upload_client.post(URL, content=data, headers=headers(c.auth, sha))
    assert replay.status_code == 200 and replay.json()["duplicated"] is True
    assert replay.json()["instanceId"] == body["instanceId"]
    assert await count(seed, "imaging_instances") == 1


async def test_same_sop_different_bytes_is_a_conflict(
    upload_client: httpx.AsyncClient, seed: Seeder, tmp_path: Path
) -> None:
    c = await seed.connector()  # legacy "ingest" scope includes ingestion:create
    data, sha = dicom(tmp_path)
    uids = SyntheticUids.from_file(tmp_path / "a.dcm")
    other, other_sha = dicom(tmp_path, "b.dcm", uids=uids, pixel_seed=5)
    first = await upload_client.post(URL, content=data, headers=headers(c.auth, sha))
    assert first.status_code == 201
    r = await upload_client.post(URL, content=other, headers=headers(c.auth, other_sha))
    assert_error(r, 409, "DICOM_INSTANCE_CONFLICT")


async def test_transport_integrity_and_request_validation(
    upload_client: httpx.AsyncClient, seed: Seeder, tmp_path: Path
) -> None:
    c = await seed.connector()
    data, sha = dicom(tmp_path)
    tampered = data[:-1] + b"X"
    corrupted = await upload_client.post(URL, content=tampered, headers=headers(c.auth, sha))
    assert_error(corrupted, 400, "INVALID_REQUEST")
    assert "X-Content-SHA256" in corrupted.json()["error"]["message"]
    missing = await upload_client.post(
        URL, content=data, headers={**c.auth, "Content-Type": "application/dicom"}
    )
    assert_error(missing, 400, "INVALID_REQUEST")
    wrong_type = await upload_client.post(
        URL, content=data, headers={**headers(c.auth, sha), "Content-Type": "application/json"}
    )
    assert_error(wrong_type, 400, "INVALID_REQUEST")
    junk = b"not a dicom file"
    invalid = await upload_client.post(
        URL, content=junk, headers=headers(c.auth, hashlib.sha256(junk).hexdigest())
    )
    assert_error(invalid, 422, "DICOM_INVALID")
    assert await count(seed, "imaging_instances") == 0


async def test_upload_body_limit_is_separate_from_json_limit(
    upload_client: httpx.AsyncClient, seed: Seeder, tmp_path: Path
) -> None:
    c = await seed.connector()
    big, big_sha = dicom(tmp_path, rows=512, columns=512)  # larger than the 64 KiB test limit
    assert len(big) > 64 * 1024
    r = await upload_client.post(URL, content=big, headers=headers(c.auth, big_sha))
    assert_error(r, 413, "PAYLOAD_TOO_LARGE")
    small, small_sha = dicom(tmp_path, "s.dcm")
    ok = await upload_client.post(URL, content=small, headers=headers(c.auth, small_sha))
    assert ok.status_code == 201


async def test_upload_requires_auth_and_its_scope(
    upload_client: httpx.AsyncClient, seed: Seeder, tmp_path: Path
) -> None:
    data, sha = dicom(tmp_path)
    assert_error(await upload_client.post(URL, content=data, headers=headers({}, sha)), 401,
                 "CONNECTOR_UNAUTHORIZED")  # fmt: skip
    no_scope = await seed.connector(scope=Scope.INGESTION_READ.value)
    r = await upload_client.post(URL, content=data, headers=headers(no_scope.auth, sha))
    assert_error(r, 403, "INSUFFICIENT_SCOPE")
    ok = await seed.connector(scope=Scope.INGESTION_CREATE.value)
    allowed = await upload_client.post(URL, content=data, headers=headers(ok.auth, sha))
    assert allowed.status_code == 201


async def test_tenant_comes_from_the_credential(
    upload_client: httpx.AsyncClient, seed: Seeder, tmp_path: Path
) -> None:
    a, b = await seed.connector(), await seed.connector()
    data, sha = dicom(tmp_path)
    ra = await upload_client.post(URL, content=data, headers=headers(a.auth, sha))
    rb = await upload_client.post(URL, content=data, headers=headers(b.auth, sha))
    assert ra.status_code == rb.status_code == 201  # same file, two tenants: independent
    assert ra.json()["organizationId"] == a.organization_id
    assert rb.json()["organizationId"] == b.organization_id
    assert ra.json()["instanceId"] != rb.json()["instanceId"]
    assert uuid.UUID(ra.json()["studyId"]) != uuid.UUID(rb.json()["studyId"])
