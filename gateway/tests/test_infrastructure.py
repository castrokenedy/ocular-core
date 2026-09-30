"""Storage abstraction, event publisher, migrations and the schema audit."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.cli import create_dev_connector
from app.core.security import hash_token
from app.events.publisher import DomainEvent, InMemoryEventPublisher
from app.storage import (
    ChecksumMismatch,
    InvalidObjectKey,
    LocalFilesystemStorageProvider,
    ObjectAlreadyExists,
    original_object_key,
)
from scripts.audit_schema import audit
from tests.conftest import ROOT, make_settings

# ------------------------------------------------------------ storage


ORG, SESSION, OBJ = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


async def test_local_storage_roundtrip(tmp_path: Path) -> None:
    storage = LocalFilesystemStorageProvider(tmp_path / "store")
    key = original_object_key(ORG, SESSION, OBJ)
    target = await storage.create_upload_target(
        key, content_type="application/dicom", expires_in_seconds=60
    )
    assert target.method == "PUT"
    assert await storage.exists(key) is False
    assert await storage.head(key) is None

    source = tmp_path / "original.dcm"
    source.write_bytes(b"DICM-bytes")
    digest = hashlib.sha256(b"DICM-bytes").hexdigest()
    meta = await storage.put_object(key, source, content_type="application/dicom", sha256=digest)
    assert meta.size_bytes == 10
    assert meta.checksum_sha256 == digest
    assert await storage.exists(key)
    assert source.read_bytes() == b"DICM-bytes"  # the original is never modified

    download = await storage.create_download_target(key, expires_in_seconds=60)
    assert download.method == "GET"
    await storage.delete(key)
    assert await storage.exists(key) is False


async def test_put_object_is_write_once(tmp_path: Path) -> None:
    storage = LocalFilesystemStorageProvider(tmp_path / "store")
    key = original_object_key(ORG, SESSION, OBJ)
    a, b = tmp_path / "a.dcm", tmp_path / "b.dcm"
    a.write_bytes(b"AAAA")
    b.write_bytes(b"BBBB")
    sha_a = hashlib.sha256(b"AAAA").hexdigest()
    await storage.put_object(key, a, content_type="application/dicom", sha256=sha_a)
    # identical re-put (retry) is idempotent
    await storage.put_object(key, a, content_type="application/dicom", sha256=sha_a)
    with pytest.raises(ObjectAlreadyExists):
        await storage.put_object(
            key, b, content_type="application/dicom", sha256=hashlib.sha256(b"BBBB").hexdigest()
        )
    stored = await storage.head(key)
    assert stored is not None
    assert stored.checksum_sha256 == sha_a


async def test_put_object_verifies_checksum(tmp_path: Path) -> None:
    storage = LocalFilesystemStorageProvider(tmp_path / "store")
    key = original_object_key(ORG, SESSION, OBJ)
    source = tmp_path / "x.dcm"
    source.write_bytes(b"data")
    with pytest.raises(ChecksumMismatch):
        await storage.put_object(key, source, content_type="application/dicom", sha256="0" * 64)
    assert await storage.exists(key) is False


@pytest.mark.parametrize(
    "key", ["../etc/passwd", "organizations/../../x", "a//b", "/abs", "a/b c", "a/./b"]
)
async def test_storage_rejects_unsafe_keys(tmp_path: Path, key: str) -> None:
    storage = LocalFilesystemStorageProvider(tmp_path)
    with pytest.raises(InvalidObjectKey):
        await storage.exists(key)


def test_original_keys_contain_only_technical_uuids() -> None:
    key = original_object_key(ORG, SESSION, OBJ)
    assert key == f"organizations/{ORG}/ingestion/{SESSION}/originals/{OBJ}.dcm"
    with pytest.raises(InvalidObjectKey):
        original_object_key(ORG, SESSION, "SILVA^MARIA.dcm")  # type: ignore[arg-type]


def test_local_storage_refuses_production(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError):
        LocalFilesystemStorageProvider(tmp_path, environment="production")


# ------------------------------------------------------------ events


async def test_in_memory_publisher() -> None:
    publisher = InMemoryEventPublisher()
    await publisher.publish(DomainEvent(event_type="x", organization_id="o"))
    assert publisher.events[0].event_type == "x"
    assert publisher.events[0].event_id


# ------------------------------------------------------------ migrations / schema audit


def _alembic(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["database_url"] = url
    return cfg


async def test_schema_audit_passes_on_migrated_database(db: AsyncEngine) -> None:
    async with db.connect() as conn:
        report = await audit(conn)
    assert report.fail == [], report.render()
    assert any("idempotency_key" in line for line in report.ok)
    markdown = report.render_markdown()
    assert "## Inventário" in markdown and "ocular_gateway_ingestion_sessions_select" in markdown


def _inventory(check: str) -> dict[str, object]:
    return {
        "exists": True,
        "rls": True,
        "force_rls": False,
        "columns": [],
        "constraints": [
            {"name": "connectors_pkey", "type": "PK", "definition": "PRIMARY KEY (id)"},
            {"name": "connectors_status_check", "type": "CHECK", "definition": check},
        ],
        "indexes": [],
        "unique_sets": [],
        "policies": [],
    }


def test_audit_flags_check_constraints_that_reject_gateway_values() -> None:
    from scripts.audit_schema import Report, _check_constraints

    legacy = "CHECK ((status = ANY (ARRAY['registered'::text, 'online'::text, 'revoked'::text])))"
    report = Report()
    _check_constraints(report, "connectors", _inventory(legacy))
    assert any("does not admit ['disabled']" in f for f in report.fail)

    compatible = legacy.replace("'revoked'::text", "'revoked'::text, 'disabled'::text")
    report = Report()
    _check_constraints(report, "connectors", _inventory(compatible))
    assert report.fail == []


async def test_audit_is_read_only(db: AsyncEngine) -> None:
    async with db.connect() as conn:
        await audit(conn)
        with pytest.raises(Exception, match="read-only"):
            await conn.execute(text("CREATE TABLE audit_should_not_write (id int)"))


async def test_baseline_is_idempotent_on_existing_schema(db: AsyncEngine) -> None:
    """0001 must be a no-op where the tables already exist (never alter/drop)."""
    from importlib import import_module

    baseline = import_module("migrations.versions.0001_baseline_pipeline_schema")
    async with db.begin() as conn:
        await conn.execute(text("INSERT INTO organizations (name) VALUES ('keep me')"))
        for statement in baseline.STATEMENTS:
            await conn.execute(text(statement))
        rows = (await conn.execute(text("SELECT name FROM organizations"))).all()
    assert [r[0] for r in rows] == ["keep me"]


def test_baseline_downgrade_is_forbidden(database_url: str) -> None:
    cfg = _alembic(database_url)
    command.downgrade(cfg, "0001_baseline")  # removing gateway-owned columns is allowed
    try:
        with pytest.raises(RuntimeError, match="cannot be downgraded"):
            command.downgrade(cfg, "base")
    finally:
        command.upgrade(cfg, "head")


# ------------------------------------------------------------ dev CLI


async def test_dev_cli_issues_a_working_token(
    database_url: str, db: AsyncEngine, client: httpx.AsyncClient
) -> None:
    result = await create_dev_connector(
        "Clínica CLI", None, "Connector CLI", make_settings(database_url)
    )
    response = await client.get(
        "/api/v1/connectors/me", headers={"Authorization": f"Bearer {result['token']}"}
    )
    assert response.status_code == 200
    assert response.json()["organizationId"] == result["organizationId"]
    async with db.connect() as conn:
        stored = (
            await conn.execute(text("SELECT token_hash, token_prefix FROM connector_credentials"))
        ).one()
    assert stored.token_hash == hash_token(result["token"])
    assert result["token"] not in (stored.token_hash, stored.token_prefix)


async def test_dev_cli_refuses_production(database_url: str) -> None:
    with pytest.raises(SystemExit):
        await create_dev_connector(
            "x", None, "y", make_settings(database_url, OCULAR_ENV="production", log_format="json")
        )
