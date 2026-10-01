"""Shared helpers for the imaging tests (plain functions — fixtures live in the test files)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from app.dicom.synthetic import SYNTHETIC_MARK
from app.storage import ObjectMetadata, ObjectStorageProvider, StorageUnavailable, TransferTarget
from tests.conftest import Seeder

# Every PHI-like value written by app.dicom.synthetic.write_test_dicom.
SYNTHETIC_PHI = [
    "OCULAR^SYNTHETIC^TEST",
    "SYNTHETIC-0001",
    "OCULAR-LOCAL-LAB",
    "19000101",
    "SYNTHETIC-ACC-1",
    SYNTHETIC_MARK,
]


async def count(seed: Seeder, table: str, organization_id: uuid.UUID | None = None) -> int:
    if organization_id is None:
        rows = await seed.fetch(f"SELECT count(*) AS n FROM {table}")
    else:
        rows = await seed.fetch(
            f"SELECT count(*) AS n FROM {table} WHERE organization_id = :org",
            org=str(organization_id),
        )
    return int(rows[0]["n"])


async def event_types(seed: Seeder, organization_id: uuid.UUID) -> list[str]:
    rows = await seed.fetch(
        "SELECT event_type FROM event_log WHERE organization_id = :org ORDER BY occurred_at",
        org=str(organization_id),
    )
    return [r["event_type"] for r in rows]


def assert_no_phi(text: str) -> None:
    for value in SYNTHETIC_PHI:
        assert value not in text, f"PHI value leaked: {value!r}"


def dump(value: Any) -> str:
    return json.dumps(value, default=str)


class SpyStorage:
    """Wraps a provider: records calls, can fail uploads, can lie on read-back."""

    def __init__(
        self,
        inner: ObjectStorageProvider,
        *,
        fail_puts: int = 0,
        corrupt_readback: bool = False,
    ) -> None:
        self.inner = inner
        self.fail_puts = fail_puts
        self.corrupt_readback = corrupt_readback
        self.calls: list[str] = []

    @property
    def name(self) -> str:
        return self.inner.name

    @property
    def bucket(self) -> str | None:
        return self.inner.bucket

    async def put_object(
        self, key: str, source: Path, *, content_type: str, sha256: str
    ) -> ObjectMetadata:
        self.calls.append("put_object")
        if self.fail_puts > 0:
            self.fail_puts -= 1
            raise StorageUnavailable("simulated outage")
        return await self.inner.put_object(key, source, content_type=content_type, sha256=sha256)

    async def create_upload_target(
        self, key: str, *, content_type: str, expires_in_seconds: int
    ) -> TransferTarget:
        return await self.inner.create_upload_target(
            key, content_type=content_type, expires_in_seconds=expires_in_seconds
        )

    async def create_download_target(self, key: str, *, expires_in_seconds: int) -> TransferTarget:
        return await self.inner.create_download_target(key, expires_in_seconds=expires_in_seconds)

    async def exists(self, key: str) -> bool:
        self.calls.append("exists")
        return await self.inner.exists(key)

    async def head(self, key: str) -> ObjectMetadata | None:
        self.calls.append("head")
        return await self.inner.head(key)

    async def download_to(self, key: str, destination: Path) -> bool:
        self.calls.append("download_to")
        return await self.inner.download_to(key, destination)

    async def read_sha256(self, key: str) -> str | None:
        self.calls.append("read_sha256")
        if self.corrupt_readback:
            return "0" * 64
        return await self.inner.read_sha256(key)

    async def delete(self, key: str) -> None:
        self.calls.append("delete")
        await self.inner.delete(key)
