"""Viewer API: timeline DTO, study/series/instances, derivatives, signed URLs (MinIO),
pagination, roles and tenant isolation."""

from __future__ import annotations

import io
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.core.admin_auth import JwtAdminTokenVerifier
from app.dicom.synthetic import SyntheticUids, write_test_dicom
from app.main import create_app
from app.schemas.viewer import DerivativeAccess, DerivativeList, DerivativeSummary
from app.services.dicom_ingestion import DicomIngestionService, IngestionOutcome
from app.services.imaging_processing import ImagingProcessingService
from app.storage.s3 import S3StorageProvider
from tests.conftest import (
    TEST_S3_ACCESS_KEY_ID,
    TEST_S3_ENDPOINT_URL,
    TEST_S3_SECRET_ACCESS_KEY,
    Seeder,
    make_settings,
)
from tests.imaging_support import SYNTHETIC_PHI
from tests.test_admin_api import _KEY, AUDIENCE, ISSUER, bearer, make_jwt
from tests.test_auth import assert_error

API = "/api/v1/imaging"


@pytest.fixture
async def viewer_client(
    database_url: str, db: AsyncEngine, s3_bucket: str
) -> AsyncIterator[httpx.AsyncClient]:
    settings = make_settings(
        database_url,
        storage_provider="s3",
        s3_bucket=s3_bucket,
        s3_endpoint_url=TEST_S3_ENDPOINT_URL,
        s3_access_key_id=TEST_S3_ACCESS_KEY_ID,
        s3_secret_access_key=TEST_S3_SECRET_ACCESS_KEY,
        s3_force_path_style=True,
        viewer_signed_url_ttl_seconds=120,
        viewer_page_size_max=50,
    )
    app = create_app(settings)

    async def resolve(token: str, header: dict[str, Any]) -> Any:
        return _KEY.public_key()

    app.state.admin_verifier = JwtAdminTokenVerifier(
        issuer=ISSUER, audience=AUDIENCE, algorithms=["RS256"], key_resolver=resolve
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gw") as client,
    ):
        yield client


class Lab:
    """Ingest + process through the real services (MinIO storage)."""

    def __init__(self, database_url: str, storage: S3StorageProvider, tmp: Path) -> None:
        self.engine = create_async_engine(database_url)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.storage = storage
        self.tmp = tmp

    async def exam(
        self, org: str, *, uids: SyntheticUids | None = None, frames: int = 1, seed: int = 0
    ) -> IngestionOutcome:
        path = self.tmp / f"{uuid.uuid4()}.dcm"
        write_test_dicom(path, uids=uids, frames=frames, pixel_seed=seed, rows=90, columns=160)
        outcome = await DicomIngestionService(self.sessions, self.storage).ingest_file(
            path, uuid.UUID(org)
        )
        await ImagingProcessingService(self.sessions, self.storage).process_instance(
            uuid.UUID(org), outcome.instance_id
        )
        return outcome


@pytest.fixture
async def lab(
    database_url: str, s3_storage: S3StorageProvider, tmp_path: Path
) -> AsyncIterator[Lab]:
    instance = Lab(database_url, s3_storage, tmp_path)
    yield instance
    await instance.engine.dispose()


async def member(seed: Seeder, role: str = "clinician") -> dict[str, str]:
    org = await seed.organization("Clínica Viewer")
    user = str(uuid.uuid4())
    await seed.member(org, user, role)
    return {"org": org, "user": user, "token": make_jwt(user)}


async def get(client: httpx.AsyncClient, who: dict[str, str], path: str, **params: Any) -> Any:
    r = await client.get(API + path, headers=bearer(who["token"]), params=params)
    assert r.status_code == 200, r.text
    return r.json()


async def test_study_series_instance_derivatives_and_signed_url(
    viewer_client: httpx.AsyncClient, lab: Lab, seed: Seeder
) -> None:
    who = await member(seed)
    outcome = await lab.exam(who["org"])

    study = await get(viewer_client, who, f"/studies/{outcome.study_id}")
    assert study["processing_status"] == "READY" and study["clinical_modalities"] == ["OCT"]
    assert study["series_count"] == 1 and study["instance_count"] == 1
    series = await get(viewer_client, who, f"/studies/{outcome.study_id}/series")
    [s] = series["items"]
    assert s["clinical_modality"] == "OCT" and s["laterality"] == "OD"
    assert s["device"] == {"manufacturer": "OCULAR-SYNTHETIC", "model": "SYNTH-OCT-LAB"}
    assert s["thumbnail_derivative_id"]
    instances = await get(viewer_client, who, f"/series/{s['id']}/instances")
    [i] = instances["items"]
    assert i["processing_status"] == "READY" and i["classification"] == "RENDERABLE_2D"
    detail = await get(viewer_client, who, f"/instances/{i['id']}")
    assert detail["sha256"] == outcome.sha256 and len(detail["derivatives"]) == 2
    assert all(
        d["is_current"] and d["source_sha256"] == outcome.sha256 for d in detail["derivatives"]
    )
    derivatives = await get(viewer_client, who, f"/instances/{i['id']}/derivatives")
    preview = next(d for d in derivatives["items"] if d["derivative_type"] == "PREVIEW")

    access = await get(viewer_client, who, f"/derivatives/{preview['id']}/access")
    assert access["mime_type"] == "image/webp" and access["method"] == "GET"
    assert (access["width"], access["height"]) == (preview["width"], preview["height"])
    assert "X-Amz-Signature" in access["url"] and access["expires_at"]
    async with httpx.AsyncClient() as plain:
        image = await plain.get(access["url"])
        assert image.status_code == 200
        assert Image.open(io.BytesIO(image.content)).size == (preview["width"], preview["height"])
        unsigned = await plain.get(access["url"].split("?")[0])
        assert unsigned.status_code == 403  # bucket is private
    for body in (study, series, instances, detail, derivatives):
        for phi in SYNTHETIC_PHI[:4]:
            assert phi not in str(body)


async def test_timeline_matrix_filters_and_pagination(
    viewer_client: httpx.AsyncClient, lab: Lab, seed: Seeder
) -> None:
    who = await member(seed)
    patient = str(uuid.uuid4())
    outcomes = [await lab.exam(who["org"]) for _ in range(3)]
    multi = await lab.exam(who["org"], frames=3)
    for n, o in enumerate([*outcomes, multi]):
        await seed.execute(
            "UPDATE imaging_studies SET patient_id = :p, study_date = CAST(:d AS date) "
            "WHERE id = :id",
            p=patient,
            d=date(2026, n + 1, 15),
            id=str(o.study_id),
        )
    page1 = await get(viewer_client, who, f"/patients/{patient}/timeline", limit=2)
    assert [e["study_date"] for e in page1["items"]] == ["2026-04-15", "2026-03-15"]  # newest first
    entry = page1["items"][0]
    assert entry["clinical_modality"] == "OCT" and entry["laterality"] == "OD"
    assert entry["processing_status"] == "READY" and entry["has_thumbnail"]
    assert entry["series_count"] == 1 and entry["instance_count"] == 1
    assert entry["devices"] == [{"manufacturer": "OCULAR-SYNTHETIC", "model": "SYNTH-OCT-LAB"}]
    page2 = await get(
        viewer_client, who, f"/patients/{patient}/timeline", limit=2, cursor=page1["next_cursor"]
    )
    assert [e["study_date"] for e in page2["items"]] == ["2026-02-15", "2026-01-15"]
    assert page2["next_cursor"] is None
    only_os = await get(viewer_client, who, f"/patients/{patient}/timeline", laterality="OS")
    assert only_os["items"] == []
    ranged = await get(
        viewer_client,
        who,
        f"/patients/{patient}/timeline",
        date_from="2026-02-01",
        date_to="2026-03-31",
    )
    assert len(ranged["items"]) == 2
    fundus = await get(viewer_client, who, f"/patients/{patient}/timeline", modality="FUNDUS")
    assert fundus["items"] == []
    r = await viewer_client.get(
        f"{API}/patients/{patient}/timeline", headers=bearer(who["token"]), params={"cursor": "%%%"}
    )
    assert_error(r, 400, "INVALID_REQUEST")
    r = await viewer_client.get(
        f"{API}/patients/{patient}/timeline", headers=bearer(who["token"]), params={"limit": 500}
    )
    assert_error(r, 400, "INVALID_REQUEST")


async def test_multiframe_instance_exposes_frame_manifest(
    viewer_client: httpx.AsyncClient, lab: Lab, seed: Seeder
) -> None:
    who = await member(seed)
    outcome = await lab.exam(who["org"], frames=5)
    detail = await get(viewer_client, who, f"/instances/{outcome.instance_id}")
    assert detail["classification"] == "MULTIFRAME"
    assert detail["frame_manifest"]["representative_frame_index"] == 2
    assert {d["frame_index"] for d in detail["derivatives"]} == {2}


async def test_tenant_isolation_everywhere(
    viewer_client: httpx.AsyncClient, lab: Lab, seed: Seeder
) -> None:
    owner, intruder = await member(seed), await member(seed)
    outcome = await lab.exam(owner["org"])
    patient = str(uuid.uuid4())
    await seed.execute("UPDATE imaging_studies SET patient_id = :p", p=patient)
    derivative = (await seed.fetch("SELECT id FROM imaging_derivatives LIMIT 1"))[0]["id"]
    paths = [
        f"/studies/{outcome.study_id}",
        f"/studies/{outcome.study_id}/series",
        f"/series/{outcome.series_id}/instances",
        f"/instances/{outcome.instance_id}",
        f"/instances/{outcome.instance_id}/derivatives",
        f"/derivatives/{derivative}/access",
    ]
    for path in paths:
        r = await viewer_client.get(API + path, headers=bearer(intruder["token"]))
        assert_error(r, 404, "NOT_FOUND")
        assert "X-Amz" not in r.text
    empty = await get(viewer_client, intruder, f"/patients/{patient}/timeline")
    assert empty["items"] == []
    for path in ("/studies/not-a-uuid", f"/derivatives/{uuid.uuid4()}/access"):
        r = await viewer_client.get(API + path, headers=bearer(owner["token"]))
        assert_error(r, 404, "NOT_FOUND")


async def test_authentication_and_roles(viewer_client: httpx.AsyncClient, seed: Seeder) -> None:
    r = await viewer_client.get(f"{API}/studies/{uuid.uuid4()}")
    assert_error(r, 401, "UNAUTHENTICATED")
    outsider = make_jwt(str(uuid.uuid4()))
    r = await viewer_client.get(f"{API}/studies/{uuid.uuid4()}", headers=bearer(outsider))
    assert_error(r, 403, "FORBIDDEN")
    guest = await member(seed, role="billing")
    r = await viewer_client.get(f"{API}/studies/{uuid.uuid4()}", headers=bearer(guest["token"]))
    assert_error(r, 403, "FORBIDDEN")


async def test_physician_role_reads_only_its_organization(
    viewer_client: httpx.AsyncClient, lab: Lab, seed: Seeder
) -> None:
    physician, other = await member(seed, role="physician"), await member(seed, role="physician")
    outcome = await lab.exam(physician["org"])
    study = await get(viewer_client, physician, f"/studies/{outcome.study_id}")
    assert study["id"] == str(outcome.study_id)
    r = await viewer_client.get(f"{API}/studies/{outcome.study_id}", headers=bearer(other["token"]))
    assert_error(r, 404, "NOT_FOUND")


# Frozen wire contract (docs/VIEWER_API_CONTRACT.md §4): changing it breaks the frontend.
DERIVATIVE_LIST_KEYS = {"instance_id", "items"}
DERIVATIVE_SUMMARY_KEYS = {
    "id",
    "derivative_type",
    "mime_type",
    "width",
    "height",
    "frame_index",
    "size_bytes",
    "derivative_sha256",
    "source_sha256",
    "pipeline_name",
    "pipeline_version",
    "renderer_version",
    "is_current",
    "created_at",
}
DERIVATIVE_ACCESS_KEYS = {
    "derivative_id",
    "derivative_type",
    "url",
    "method",
    "expires_at",
    "mime_type",
    "width",
    "height",
    "frame_index",
    "derivative_sha256",
}


def test_derivative_schemas_match_the_contract() -> None:
    assert set(DerivativeList.model_fields) == DERIVATIVE_LIST_KEYS
    assert set(DerivativeSummary.model_fields) == DERIVATIVE_SUMMARY_KEYS
    assert set(DerivativeAccess.model_fields) == DERIVATIVE_ACCESS_KEYS
    required = {name for name, f in DerivativeList.model_fields.items() if f.is_required()}
    assert required == DERIVATIVE_LIST_KEYS


async def test_derivatives_endpoint_contract(
    viewer_client: httpx.AsyncClient, lab: Lab, seed: Seeder
) -> None:
    who = await member(seed, role="physician")
    outcome = await lab.exam(who["org"])
    body = await get(viewer_client, who, f"/instances/{outcome.instance_id}/derivatives")
    # An object envelope, not a bare array, and not paginated (no next_cursor/limit).
    assert isinstance(body, dict) and set(body) == DERIVATIVE_LIST_KEYS
    assert body["instance_id"] == str(outcome.instance_id)
    assert isinstance(body["items"], list) and len(body["items"]) == 2
    for item in body["items"]:
        assert set(item) == DERIVATIVE_SUMMARY_KEYS  # no per-item instance_id
        assert item["derivative_type"] in {"THUMBNAIL", "PREVIEW"}
    detail = await get(viewer_client, who, f"/instances/{outcome.instance_id}")
    assert {d["id"] for d in detail["derivatives"]} == {d["id"] for d in body["items"]}
    assert detail["laterality"] in {"OD", "OS", "OU", "UNKNOWN"}
    access = await get(viewer_client, who, f"/derivatives/{body['items'][0]['id']}/access")
    assert set(access) == DERIVATIVE_ACCESS_KEYS


async def test_signed_url_is_never_logged(
    viewer_client: httpx.AsyncClient, lab: Lab, seed: Seeder, caplog: pytest.LogCaptureFixture
) -> None:
    who = await member(seed)
    await lab.exam(who["org"])
    derivative = (await seed.fetch("SELECT id FROM imaging_derivatives LIMIT 1"))[0]["id"]
    caplog.set_level(logging.DEBUG)
    access = await get(viewer_client, who, f"/derivatives/{derivative}/access")
    logged = "\n".join(r.getMessage() + str(r.__dict__) for r in caplog.records)
    assert access["url"] not in logged and "X-Amz-Signature" not in logged
    assert who["token"] not in logged
