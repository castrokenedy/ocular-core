"""DEFINITION OF DONE — cloud offline → C-STORE Success → durable spool → connector
restart → cloud online → automatic sync → DICOM in PostgreSQL/MinIO → zero duplication.

Everything is real: pynetdicom associations, the connector's SQLite + filesystem
spool, the Gateway app served by uvicorn over HTTP, PostgreSQL (migrated by
Alembic) and MinIO. The Gateway is "offline" simply because nothing listens on
its port until step 11.

Needs the Local Lab backends (`docker compose up -d postgres minio`) and the
Gateway sources next to this project (../gateway). Skipped when they are not
available, unless REQUIRE_E2E=1.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import sys
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pydicom
import pytest

from ocular_connector.app import ConnectorApp
from ocular_connector.devtools import generate_test_dicom, send_dicom
from ocular_connector.spooldb import State
from tests.conftest import SENDER, free_port, make_settings

pytestmark = pytest.mark.e2e

GATEWAY_DIR = Path(__file__).resolve().parents[2] / "gateway"
DB_URL = os.environ.get(
    "E2E_DATABASE_URL",
    "postgresql+asyncpg://ocular:ocular_local_only@127.0.0.1:55432/ocular_connector_e2e",
)
S3_ENDPOINT = os.environ.get("TEST_S3_ENDPOINT_URL", "http://127.0.0.1:59000")
S3_KEY = os.environ.get("TEST_S3_ACCESS_KEY_ID", "ocular-minio-admin")
S3_SECRET = os.environ.get("TEST_S3_SECRET_ACCESS_KEY", "ocular_minio_local_only")


def _unavailable(reason: str) -> None:
    if os.environ.get("REQUIRE_E2E") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.fixture(scope="module")
def backends() -> Iterator[dict[str, Any]]:
    if not (GATEWAY_DIR / "app").is_dir():
        _unavailable("Gateway sources not found next to the connector.")
    if str(GATEWAY_DIR) not in sys.path:
        sys.path.insert(0, str(GATEWAY_DIR))
    try:
        import boto3
        from alembic import command
        from alembic.config import Config
        from sqlalchemy import text
        from sqlalchemy.engine import make_url
        from sqlalchemy.ext.asyncio import create_async_engine
    except ImportError as exc:  # pragma: no cover
        _unavailable(f"Gateway dependencies missing: {exc}")

    async def recreate() -> None:
        parsed = make_url(DB_URL)
        admin = create_async_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
        try:
            async with admin.connect() as conn:
                await conn.execute(
                    text(f'DROP DATABASE IF EXISTS "{parsed.database}" WITH (FORCE)')
                )
                await conn.execute(text(f'CREATE DATABASE "{parsed.database}"'))
                await conn.execute(
                    text(f'ALTER DATABASE "{parsed.database}" SET synchronous_commit TO off')
                )
        finally:
            await admin.dispose()

    try:
        asyncio.run(recreate())
    except OSError as exc:
        _unavailable(f"PostgreSQL not reachable: {exc}")
    cfg = Config(str(GATEWAY_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(GATEWAY_DIR / "migrations"))
    cfg.attributes["database_url"] = DB_URL
    command.upgrade(cfg, "head")

    s3 = boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id=S3_KEY,
        aws_secret_access_key=S3_SECRET,
    )
    bucket = f"ocular-e2e-{uuid.uuid4().hex[:10]}"
    try:
        s3.create_bucket(Bucket=bucket)
    except Exception as exc:
        _unavailable(f"MinIO not reachable: {exc}")
    yield {"s3": s3, "bucket": bucket}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        for obj in page.get("Contents", []):
            s3.delete_object(Bucket=bucket, Key=obj["Key"])
    s3.delete_bucket(Bucket=bucket)


class GatewayServer:
    """The real Gateway app on a real port, started/stopped on demand."""

    def __init__(self, port: int, bucket: str) -> None:
        self.port = port
        self.bucket = bucket
        self._server: Any = None
        self._thread: threading.Thread | None = None
        self.admin_verifier: Any = None  # Viewer API tests plug a test JWT verifier

    def settings(self) -> Any:
        from app.core.config import Settings

        return Settings(
            OCULAR_ENV="test",
            database_url=DB_URL,
            log_format="console",
            log_level="WARNING",
            storage_provider="s3",
            s3_bucket=self.bucket,
            s3_endpoint_url=S3_ENDPOINT,
            s3_access_key_id=S3_KEY,
            s3_secret_access_key=S3_SECRET,
            s3_force_path_style=True,
            storage_verify_readback=True,
        )

    def start(self) -> None:
        import uvicorn
        from app.main import create_app

        app = create_app(self.settings())
        if self.admin_verifier is not None:
            app.state.admin_verifier = self.admin_verifier
        config = uvicorn.Config(
            app, host="127.0.0.1", port=self.port, log_level="warning", lifespan="on"
        )
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        wait_for(lambda: bool(self._server.started), 20)

    def stop(self) -> None:
        if self._server is not None:
            self._server.should_exit = True
            assert self._thread is not None
            self._thread.join(15)


def wait_for(predicate: Callable[[], bool], timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.1)
    raise AssertionError("condition not reached in time")


def query(sql: str, **params: Any) -> list[dict[str, Any]]:
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    async def run() -> list[dict[str, Any]]:
        engine = create_async_engine(DB_URL)
        try:
            async with engine.connect() as conn:
                return [dict(r._mapping) for r in await conn.execute(text(sql), params)]
        finally:
            await engine.dispose()

    return asyncio.run(run())


def test_cloud_offline_to_online_definition_of_done(
    backends: dict[str, Any], tmp_path: Path
) -> None:
    from app.cli import create_dev_connector

    port = free_port()
    gateway = GatewayServer(port, backends["bucket"])
    issued = asyncio.run(
        create_dev_connector("Clínica E2E", None, "Connector E2E", gateway.settings())
    )
    token_file = tmp_path / "secrets" / "connector-token"
    token_file.parent.mkdir()
    token_file.write_text(issued["token"])
    data_dir = tmp_path / "connector-data"

    def connector() -> ConnectorApp:
        app = ConnectorApp(
            make_settings(
                data_dir,
                connector_gateway_url=f"http://127.0.0.1:{port}",
                connector_token=None,
                connector_token_file=token_file,
                connector_sync_backoff_base_seconds=0.2,
                connector_sync_backoff_max_seconds=1.0,
                connector_sync_poll_seconds=0.2,
            )
        )
        app.start()
        return app

    sample = generate_test_dicom(tmp_path / "exam.dcm", frames=2)
    sop = str(pydicom.dcmread(sample, stop_before_pixels=True).SOPInstanceUID)

    # 1-2. Gateway unavailable (nothing listens), connector available
    app = connector()
    try:
        # 3. C-ECHO
        echo = send_dicom(
            [],
            host="127.0.0.1",
            port=app.listener.port,
            called_aet="OCULAR_CONNECTOR",
            calling_aet=SENDER,
        )
        assert echo.echo_status == 0x0000
        # 4-5. C-STORE → Success with the cloud offline
        stored = send_dicom(
            [sample],
            host="127.0.0.1",
            port=app.listener.port,
            called_aet="OCULAR_CONNECTOR",
            calling_aet=SENDER,
        )
        assert stored.store_statuses == [0x0000]
        # 6-7. file in the spool, row in SQLite
        [item] = app.db.all_items()
        spooled = data_dir / item.local_path
        assert spooled.is_file()
        local_sha = hashlib.sha256(spooled.read_bytes()).hexdigest()
        assert item.sha256 == local_sha and item.sop_instance_uid == sop
        wait_for(lambda: app.db.all_items()[0].attempt_count >= 1)  # it tried and failed
        assert app.db.all_items()[0].state in (State.RETRY, State.UPLOADING, State.STORED)
        assert app.ready()[0] is True  # still accepting exams while the cloud is down
    finally:
        # 8. restart the connector (new process state; only disk survives)
        app.stop()
    app = connector()
    try:
        # 9-10. file still there, item still waiting for sync
        [item] = app.db.all_items()
        assert spooled.is_file() and item.state in (State.STORED, State.RETRY)
        assert item.synced_at is None
        assert app.recovery is not None and app.recovery.verified == 1

        # 11-12. Gateway comes back; the worker syncs by itself
        gateway.start()
        wait_for(lambda: app.db.all_items()[0].state is State.SYNCED, 60)
        [item] = app.db.all_items()
        assert item.organization_id == issued["organizationId"]
        assert item.connector_id == issued["connectorId"]

        # 13-15. Study / Series / Instance in PostgreSQL
        studies = query("SELECT id, organization_id, status, metadata FROM imaging_studies")
        assert len(studies) == 1 and str(studies[0]["organization_id"]) == issued["organizationId"]
        assert studies[0]["metadata"]["connector_id"] == issued["connectorId"]
        assert len(query("SELECT id FROM imaging_series")) == 1
        [instance] = query(
            "SELECT id, sop_instance_uid, sha256, storage_path, storage_status "
            "FROM imaging_instances"
        )
        assert instance["sop_instance_uid"] == sop and instance["storage_status"] == "stored"
        assert str(instance["id"]) == item.remote_instance_id
        # 16-17. object in MinIO with the same SHA-256 as the local spool
        body = backends["s3"].get_object(Bucket=backends["bucket"], Key=instance["storage_path"])
        assert hashlib.sha256(body["Body"].read()).hexdigest() == local_sha == instance["sha256"]
        # 18. connector state SYNCED (asserted above); correlation = item id
        [job] = query("SELECT correlation_id FROM processing_jobs")
        assert job["correlation_id"] == item.id

        # 19-20. resend the same DICOM → no cloud duplication
        again = send_dicom(
            [sample],
            host="127.0.0.1",
            port=app.listener.port,
            called_aet="OCULAR_CONNECTOR",
            calling_aet=SENDER,
        )
        assert again.store_statuses == [0x0000]
        assert len(app.db.all_items()) == 1  # local duplicate, no new copy
        # force a re-upload of the same bytes too: the Gateway answers "duplicate"
        with app.db.transaction() as conn:
            app.db.transition(conn, item.id, State.STORED, code="test_forced_resync")
        app.sync.wake()
        wait_for(lambda: app.db.all_items()[0].state is State.SYNCED, 30)
        assert app.db.item_events(item.id)[-1]["code"] == "duplicate"
        for table in ("imaging_studies", "imaging_series", "imaging_instances", "processing_jobs"):
            assert len(query(f"SELECT id FROM {table}")) == 1, table
        listed = backends["s3"].list_objects_v2(Bucket=backends["bucket"])
        assert len(listed.get("Contents", [])) == 1
    finally:
        app.stop()
        gateway.stop()


def test_gateway_conflict_is_quarantined_by_the_connector(
    backends: dict[str, Any], tmp_path: Path
) -> None:
    """Two connectors of one clinic send the same SOPInstanceUID with different bytes:
    the second is rejected by the Gateway and quarantined locally, never lost."""
    from app.cli import create_dev_connector

    port = free_port()
    gateway = GatewayServer(port, backends["bucket"])
    gateway.start()
    org = str(uuid.uuid4())
    first = asyncio.run(create_dev_connector("Clínica C", org, "A", gateway.settings()))
    second = asyncio.run(create_dev_connector("Clínica C", org, "B", gateway.settings()))
    a = generate_test_dicom(tmp_path / "a.dcm")
    src = pydicom.dcmread(a, stop_before_pixels=True)
    b = generate_test_dicom(
        tmp_path / "b.dcm",
        study_uid=str(src.StudyInstanceUID),
        series_uid=str(src.SeriesInstanceUID),
        sop_uid=str(src.SOPInstanceUID),
        pixel_seed=3,
    )
    apps = []
    try:
        for n, (issued, file) in enumerate(((first, a), (second, b))):
            app = ConnectorApp(
                make_settings(
                    tmp_path / f"c{n}",
                    connector_gateway_url=f"http://127.0.0.1:{port}",
                    connector_token=issued["token"],
                    connector_sync_poll_seconds=0.2,
                )
            )
            app.start()
            apps.append(app)
            assert send_dicom(
                [file],
                host="127.0.0.1",
                port=app.listener.port,
                called_aet="OCULAR_CONNECTOR",
                calling_aet=SENDER,
            ).store_statuses == [0]
            wait_for(
                lambda app=app: (
                    app.db.all_items()[0].state  # type: ignore[misc]
                    in (State.SYNCED, State.QUARANTINED)
                ),
                60,
            )
        assert apps[0].db.all_items()[0].state is State.SYNCED
        loser = apps[1].db.all_items()[0]
        assert loser.state is State.QUARANTINED
        assert loser.quarantine_reason == "gateway:DICOM_INSTANCE_CONFLICT"
        assert (tmp_path / "c1" / loser.local_path).is_file()
    finally:
        for app in apps:
            app.stop()
        gateway.stop()


def test_cstore_to_viewer_signed_url(backends: dict[str, Any], tmp_path: Path) -> None:
    """Sprint 04E-A DoD: DICOM → C-STORE → Connector → Gateway → PostgreSQL/MinIO →
    imaging worker → THUMBNAIL + PREVIEW → Viewer API → signed URL → image bytes."""
    import io
    import time as _time

    import httpx
    import jwt
    from app.cli import create_dev_connector
    from app.core.admin_auth import JwtAdminTokenVerifier
    from app.services.imaging_processing import ImagingProcessingService
    from app.storage.s3 import S3StorageProvider
    from app.workers.imaging_worker import ImagingWorker, WorkerConfig
    from app.workers.queue import PostgresJobQueue
    from cryptography.hazmat.primitives.asymmetric import rsa
    from PIL import Image
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    port = free_port()
    gateway = GatewayServer(port, backends["bucket"])
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    async def resolve(token: str, header: dict[str, Any]) -> Any:
        return key.public_key()

    issuer, audience = "https://idp.e2e.test/auth/v1", "authenticated"
    gateway.admin_verifier = JwtAdminTokenVerifier(
        issuer=issuer, audience=audience, algorithms=["RS256"], key_resolver=resolve
    )
    issued = asyncio.run(create_dev_connector("Clínica Viewer E2E", None, "C", gateway.settings()))
    org = issued["organizationId"]
    user = str(uuid.uuid4())
    _exec(
        "INSERT INTO org_members (organization_id, user_id, role) "
        f"VALUES ('{org}', '{user}', 'clinician')"
    )
    now = int(_time.time())
    user_jwt = jwt.encode(
        {"sub": user, "iss": issuer, "aud": audience, "iat": now, "exp": now + 600},
        key,
        algorithm="RS256",
    )

    gateway.start()
    app = ConnectorApp(
        make_settings(
            tmp_path / "c",
            connector_gateway_url=f"http://127.0.0.1:{port}",
            connector_token=issued["token"],
            connector_sync_poll_seconds=0.2,
        )
    )
    app.start()
    try:
        sample = generate_test_dicom(tmp_path / "exam.dcm", frames=3)
        assert send_dicom(
            [sample],
            host="127.0.0.1",
            port=app.listener.port,
            called_aet="OCULAR_CONNECTOR",
            calling_aet=SENDER,
        ).store_statuses == [0]
        wait_for(lambda: app.db.all_items()[0].state is State.SYNCED, 60)
        instance_id = app.db.all_items()[0].remote_instance_id
        [inst] = query(
            f"SELECT id, sha256, storage_path FROM imaging_instances WHERE id = '{instance_id}'"
        )
        original_sha = inst["sha256"]

        # the imaging worker (separate from the HTTP gateway) consumes the job
        async def run_worker() -> Any:
            engine = create_async_engine(DB_URL)
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            storage = S3StorageProvider(
                bucket=backends["bucket"],
                region="us-east-1",
                endpoint_url=S3_ENDPOINT,
                access_key_id=S3_KEY,
                secret_access_key=S3_SECRET,
                force_path_style=True,
            )
            worker = ImagingWorker(
                sessions,
                PostgresJobQueue(sessions),
                ImagingProcessingService(sessions, storage),
                WorkerConfig(poll_seconds=0.1),
            )
            try:
                return await worker.run(max_jobs=pending)
            finally:
                await engine.dispose()

        pending = len(
            query(
                "SELECT id FROM processing_jobs WHERE entity_type = 'imaging_instance' "
                "AND status IN ('queued', 'retrying')"
            )
        )
        stats = asyncio.run(run_worker())
        assert stats.succeeded == pending >= 1  # drains the whole queue

        auth = {"Authorization": f"Bearer {user_jwt}"}
        base = f"http://127.0.0.1:{port}/api/v1/imaging"
        with httpx.Client(timeout=30) as http:
            detail = http.get(f"{base}/instances/{instance_id}", headers=auth).json()
            assert detail["processing_status"] == "READY"
            assert detail["classification"] == "MULTIFRAME"
            assert detail["frame_manifest"]["representative_frame_index"] == 1
            types = {d["derivative_type"]: d for d in detail["derivatives"]}
            assert set(types) == {"THUMBNAIL", "PREVIEW"}
            for d in types.values():
                assert d["source_sha256"] == original_sha != d["derivative_sha256"]
            access = http.get(
                f"{base}/derivatives/{types['PREVIEW']['id']}/access", headers=auth
            ).json()
            image = http.get(access["url"])
            assert image.status_code == 200 and access["mime_type"] == "image/webp"
            assert (
                hashlib.sha256(image.content).hexdigest() == types["PREVIEW"]["derivative_sha256"]
            )
            assert Image.open(io.BytesIO(image.content)).size == (access["width"], access["height"])

        # the original is untouched
        body = backends["s3"].get_object(Bucket=backends["bucket"], Key=inst["storage_path"])
        assert hashlib.sha256(body["Body"].read()).hexdigest() == original_sha
        assert (
            query(f"SELECT sha256 FROM imaging_instances WHERE id = '{instance_id}'")[0]["sha256"]
            == original_sha
        )

        # re-processing does not duplicate
        async def reprocess() -> Any:
            engine = create_async_engine(DB_URL)
            try:
                storage = S3StorageProvider(
                    bucket=backends["bucket"],
                    region="us-east-1",
                    endpoint_url=S3_ENDPOINT,
                    access_key_id=S3_KEY,
                    secret_access_key=S3_SECRET,
                    force_path_style=True,
                )
                return await ImagingProcessingService(
                    async_sessionmaker(engine, expire_on_commit=False), storage
                ).process_instance(uuid.UUID(org), uuid.UUID(instance_id))
            finally:
                await engine.dispose()

        assert asyncio.run(reprocess()).derivatives_created == 0
        assert (
            len(query(f"SELECT id FROM imaging_derivatives WHERE instance_id = '{instance_id}'"))
            == 2
        )
    finally:
        app.stop()
        gateway.stop()


def _exec(sql: str) -> None:
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    async def run() -> None:
        engine = create_async_engine(DB_URL)
        try:
            async with engine.begin() as conn:
                await conn.execute(text(sql))
        finally:
            await engine.dispose()

    asyncio.run(run())
