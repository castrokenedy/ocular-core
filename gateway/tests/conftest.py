"""Test fixtures — tests run against a REAL PostgreSQL (constraints, locks and
ON CONFLICT semantics cannot be faked).

TEST_DATABASE_URL (default: the docker-compose postgres on :55432) must point to
a server where the user can create databases. The test database is dropped and
recreated once per session and migrated with Alembic (`upgrade head`).
"""

from __future__ import annotations

import asyncio
import os
import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import Settings
from app.core.security import generate_connector_token
from app.main import create_app

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEST_DB = (
    "postgresql+asyncpg://ocular:ocular_local_only@127.0.0.1:55432/ocular_gateway_test"
)
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DB)
UNREACHABLE_DATABASE_URL = "postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none"

TABLES = (
    "org_members",
    "event_log",
    "audit_logs",
    "processing_jobs",
    "ingestion_sessions",
    "connector_credentials",
    "connectors",
    "organizations",
)


async def _recreate_database(url: str) -> None:
    parsed = make_url(url)
    admin = create_async_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as conn:
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{parsed.database}" WITH (FORCE)'))
            await conn.execute(text(f'CREATE DATABASE "{parsed.database}"'))
            # Throw-away test database only: commits need not wait for fsync (slow disks).
            # The Local Lab / real databases keep full durability.
            await conn.execute(
                text(f'ALTER DATABASE "{parsed.database}" SET synchronous_commit TO off')
            )
    finally:
        await admin.dispose()


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    try:
        asyncio.run(_recreate_database(TEST_DATABASE_URL))
    except OSError as exc:  # pragma: no cover - environment problem, fail loudly
        pytest.exit(
            f"PostgreSQL not reachable at TEST_DATABASE_URL ({exc}). "
            "Start it with: docker compose up -d postgres",
            returncode=3,
        )
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["database_url"] = TEST_DATABASE_URL
    command.upgrade(cfg, "head")
    yield TEST_DATABASE_URL


def make_settings(database_url: str, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "OCULAR_ENV": "test",
        "database_url": database_url,
        "log_format": "console",
        "log_level": "WARNING",
        "db_pool_size": 20,
        "db_max_overflow": 20,
        "db_connect_timeout_seconds": 10,
        "db_readiness_timeout_seconds": 2,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def settings(database_url: str) -> Settings:
    return make_settings(database_url)


@pytest.fixture
async def db(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database_url)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {', '.join(TABLES)} RESTART IDENTITY CASCADE"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def app(settings: Settings, db: AsyncEngine) -> AsyncIterator[FastAPI]:
    application = create_app(settings)
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://gateway.test") as c:
        yield c


# --------------------------------------------------------------------------- seeding


@dataclass
class SeededConnector:
    organization_id: str
    connector_id: str
    credential_id: str
    token: str

    @property
    def auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


class Seeder:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def organization(self, name: str = "Clínica") -> str:
        org_id = str(uuid.uuid4())
        async with self.engine.begin() as conn:
            await conn.execute(
                text("INSERT INTO organizations (id, name) VALUES (:id, :name)"),
                {"id": org_id, "name": name},
            )
        return org_id

    async def connector(
        self,
        organization_id: str | None = None,
        *,
        connector_status: str = "registered",
        credential_status: str = "active",
        revoked_at: datetime | None = None,
        credential_organization_id: str | None = None,
        name: str = "Connector Recepção — Unidade Sul",
        scope: str | None = "ingest",
        expires_at: datetime | None = None,
    ) -> SeededConnector:
        org_id = organization_id or await self.organization()
        connector_id, credential_id = str(uuid.uuid4()), str(uuid.uuid4())
        token = generate_connector_token()
        async with self.engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO connectors (id, organization_id, name, status, metadata) "
                    "VALUES (:id, :org, :name, :status, '{}')"
                ),
                {"id": connector_id, "org": org_id, "name": name, "status": connector_status},
            )
            await conn.execute(
                text(
                    "INSERT INTO connector_credentials (id, organization_id, connector_id, "
                    "token_prefix, token_hash, scope, status, revoked_at, expires_at, metadata) "
                    "VALUES (:id, :org, :cid, :prefix, :hash, :scope, :status, :revoked_at, "
                    ":expires_at, '{}')"
                ),
                {
                    "id": credential_id,
                    "org": credential_organization_id or org_id,
                    "cid": connector_id,
                    "prefix": token.token_prefix,
                    "hash": token.token_hash,
                    "status": credential_status,
                    "revoked_at": revoked_at,
                    "scope": scope,
                    "expires_at": expires_at,
                },
            )
        return SeededConnector(org_id, connector_id, credential_id, token.plaintext)

    async def member(self, organization_id: str, user_id: str, role: str | None = "admin") -> None:
        async with self.engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO org_members (organization_id, user_id, role) "
                    "VALUES (:org, :user, :role)"
                ),
                {"org": organization_id, "user": user_id, "role": role},
            )

    async def fetch(self, sql: str, **params: Any) -> list[dict[str, Any]]:
        async with self.engine.connect() as conn:
            result = await conn.execute(text(sql), params)
            return [dict(row._mapping) for row in result]

    async def execute(self, sql: str, **params: Any) -> None:
        async with self.engine.begin() as conn:
            await conn.execute(text(sql), params)


@pytest.fixture
def seed(db: AsyncEngine) -> Seeder:
    return Seeder(db)


@pytest.fixture
async def connector(seed: Seeder) -> SeededConnector:
    return await seed.connector()


SESSION_BODY = {
    "studyInstanceUID": "1.2.826.0.1.3680043.8.498.0000000001",
    "expectedInstances": 128,
    "source": "dicom",
    "metadata": {"modality": "OCT"},
}


# --------------------------------------------------------------------------- S3 (MinIO)
# S3 tests run against the Local Lab MinIO (`docker compose up -d minio`), in a
# throw-away bucket created with the MinIO root user. Unreachable MinIO → skipped,
# unless REQUIRE_S3_TESTS=1 (CI), which turns the skip into a failure.

TEST_S3_ENDPOINT_URL = os.environ.get("TEST_S3_ENDPOINT_URL", "http://127.0.0.1:59000")
TEST_S3_ACCESS_KEY_ID = os.environ.get("TEST_S3_ACCESS_KEY_ID", "ocular-minio-admin")
TEST_S3_SECRET_ACCESS_KEY = os.environ.get("TEST_S3_SECRET_ACCESS_KEY", "ocular_minio_local_only")


def _s3_client() -> Any:
    import boto3
    from botocore.config import Config as BotoConfig

    return boto3.client(
        "s3",
        endpoint_url=TEST_S3_ENDPOINT_URL,
        region_name="us-east-1",
        aws_access_key_id=TEST_S3_ACCESS_KEY_ID,
        aws_secret_access_key=TEST_S3_SECRET_ACCESS_KEY,
        config=BotoConfig(
            s3={"addressing_style": "path"},
            connect_timeout=2,
            read_timeout=10,
            retries={"max_attempts": 1},
        ),
    )


@pytest.fixture(scope="session")
def s3_bucket() -> Iterator[str]:
    from botocore.exceptions import BotoCoreError, ClientError

    client = _s3_client()
    bucket = f"ocular-test-{uuid.uuid4().hex[:12]}"
    try:
        client.create_bucket(Bucket=bucket)
    except (BotoCoreError, ClientError) as exc:
        if os.environ.get("REQUIRE_S3_TESTS") == "1":
            pytest.fail(f"MinIO not reachable at {TEST_S3_ENDPOINT_URL}: {exc}")
        pytest.skip(f"MinIO not reachable at {TEST_S3_ENDPOINT_URL} (docker compose up -d minio)")
    yield bucket
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            client.delete_object(Bucket=bucket, Key=item["Key"])
    client.delete_bucket(Bucket=bucket)


@pytest.fixture
def s3_storage(s3_bucket: str) -> Any:
    from app.storage.s3 import S3StorageProvider

    return S3StorageProvider(
        bucket=s3_bucket,
        region="us-east-1",
        endpoint_url=TEST_S3_ENDPOINT_URL,
        access_key_id=TEST_S3_ACCESS_KEY_ID,
        secret_access_key=TEST_S3_SECRET_ACCESS_KEY,
        force_path_style=True,
    )
