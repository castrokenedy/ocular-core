"""S3StorageProvider against a real S3-compatible server (Local Lab MinIO)."""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.core.config import StorageProviderName
from app.storage import (
    ChecksumMismatch,
    InvalidObjectKey,
    LocalFilesystemStorageProvider,
    ObjectAlreadyExists,
    StorageError,
    StorageUnavailable,
    imaging_original_key,
)
from app.storage.factory import build_storage_provider
from app.storage.s3 import S3StorageProvider, b64_to_hex, hex_to_b64
from tests.conftest import TEST_S3_ACCESS_KEY_ID, TEST_S3_SECRET_ACCESS_KEY, make_settings

DICOM = "application/dicom"


def _file(tmp_path: Path, name: str, content: bytes) -> tuple[Path, str]:
    path = tmp_path / name
    path.write_bytes(content)
    return path, hashlib.sha256(content).hexdigest()


def _key() -> str:
    return imaging_original_key(uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4())


async def test_upload_head_exists_and_readback(
    s3_storage: S3StorageProvider, tmp_path: Path
) -> None:
    content = b"DICM" + bytes(range(256)) * 40
    source, digest = _file(tmp_path, "a.dcm", content)
    key = _key()
    assert await s3_storage.exists(key) is False
    assert await s3_storage.head(key) is None
    assert await s3_storage.read_sha256(key) is None

    meta = await s3_storage.put_object(key, source, content_type=DICOM, sha256=digest)
    assert meta.size_bytes == len(content)
    assert meta.checksum_sha256 == digest  # server-computed x-amz-checksum-sha256
    assert await s3_storage.exists(key)
    head = await s3_storage.head(key)
    assert head is not None and head.content_type == DICOM and head.checksum_sha256 == digest
    assert await s3_storage.read_sha256(key) == digest
    assert source.read_bytes() == content  # the source original is only read


async def test_write_once_never_overwrites(s3_storage: S3StorageProvider, tmp_path: Path) -> None:
    a, sha_a = _file(tmp_path, "a.dcm", b"A" * 1000)
    b, sha_b = _file(tmp_path, "b.dcm", b"B" * 1000)
    key = _key()
    await s3_storage.put_object(key, a, content_type=DICOM, sha256=sha_a)
    # identical retry is idempotent
    again = await s3_storage.put_object(key, a, content_type=DICOM, sha256=sha_a)
    assert again.checksum_sha256 == sha_a
    with pytest.raises(ObjectAlreadyExists):
        await s3_storage.put_object(key, b, content_type=DICOM, sha256=sha_b)
    assert await s3_storage.read_sha256(key) == sha_a


async def test_concurrent_writers_of_one_key_keep_the_first_object(
    s3_storage: S3StorageProvider, tmp_path: Path
) -> None:
    key = _key()
    files = [_file(tmp_path, f"{i}.dcm", bytes([i]) * 2048) for i in range(6)]
    results = await asyncio.gather(
        *(s3_storage.put_object(key, p, content_type=DICOM, sha256=h) for p, h in files),
        return_exceptions=True,
    )
    winners = [r for r in results if not isinstance(r, BaseException)]
    assert len(winners) == 1
    assert all(isinstance(r, StorageError) for r in results if isinstance(r, BaseException))
    stored = await s3_storage.read_sha256(key)
    assert stored in {h for _, h in files}


async def test_wrong_checksum_is_rejected_by_the_server(
    s3_storage: S3StorageProvider, tmp_path: Path
) -> None:
    source, _ = _file(tmp_path, "x.dcm", b"real bytes")
    key = _key()
    with pytest.raises(ChecksumMismatch):
        await s3_storage.put_object(
            key, source, content_type=DICOM, sha256=hashlib.sha256(b"other").hexdigest()
        )
    assert await s3_storage.exists(key) is False  # nothing half-written


async def test_checksum_is_not_the_etag(s3_storage: S3StorageProvider, tmp_path: Path) -> None:
    source, digest = _file(tmp_path, "e.dcm", b"etag-is-not-sha256")
    key = _key()
    await s3_storage.put_object(key, source, content_type=DICOM, sha256=digest)
    raw = s3_storage._client.head_object(  # type: ignore[attr-defined]
        Bucket=s3_storage.bucket, Key=key, ChecksumMode="ENABLED"
    )
    assert raw["ETag"].strip('"') != digest
    assert b64_to_hex(raw["ChecksumSHA256"]) == digest
    assert raw["Metadata"]["sha256"] == digest


async def test_presigned_targets(s3_storage: S3StorageProvider, tmp_path: Path) -> None:
    source, digest = _file(tmp_path, "p.dcm", b"presigned")
    key = _key()
    upload = await s3_storage.create_upload_target(key, content_type=DICOM, expires_in_seconds=60)
    assert upload.method == "PUT" and upload.headers["If-None-Match"] == "*"
    async with httpx.AsyncClient() as http:
        put = await http.put(upload.url, content=source.read_bytes(), headers=upload.headers)
        assert put.status_code == 200, put.text
        again = await http.put(upload.url, content=b"overwrite", headers=upload.headers)
        assert again.status_code == 412  # write-once also for presigned uploads
        download = await s3_storage.create_download_target(key, expires_in_seconds=60)
        got = await http.get(download.url)
    assert hashlib.sha256(got.content).hexdigest() == digest


async def test_unreachable_endpoint_is_storage_unavailable(tmp_path: Path) -> None:
    storage = S3StorageProvider(
        bucket="whatever",
        region="us-east-1",
        endpoint_url="http://127.0.0.1:1",
        access_key_id="x",
        secret_access_key="y",
        force_path_style=True,
        connect_timeout_seconds=0.5,
        max_attempts=1,
    )
    source, digest = _file(tmp_path, "u.dcm", b"u")
    with pytest.raises(StorageUnavailable):
        await storage.put_object(_key(), source, content_type=DICOM, sha256=digest)
    with pytest.raises(StorageUnavailable):
        await storage.head(_key())


async def test_missing_bucket_is_a_permanent_error(tmp_path: Path, s3_bucket: str) -> None:
    storage = S3StorageProvider(
        bucket=f"{s3_bucket}-missing",
        region="us-east-1",
        endpoint_url="http://127.0.0.1:59000",
        access_key_id=TEST_S3_ACCESS_KEY_ID,
        secret_access_key=TEST_S3_SECRET_ACCESS_KEY,
        force_path_style=True,
    )
    source, digest = _file(tmp_path, "m.dcm", b"m")
    with pytest.raises(StorageError) as info:
        await storage.put_object(_key(), source, content_type=DICOM, sha256=digest)
    assert not isinstance(info.value, StorageUnavailable)  # not retried as transient


@pytest.mark.parametrize("key", ["../x", "a//b", "organizations/../../etc", "a b"])
async def test_unsafe_keys_are_rejected(s3_storage: S3StorageProvider, key: str) -> None:
    with pytest.raises(InvalidObjectKey):
        await s3_storage.head(key)


def test_imaging_key_contains_only_internal_uuids() -> None:
    org, study, series, instance = (uuid.uuid4() for _ in range(4))
    key = imaging_original_key(org, study, series, instance)
    assert key == (
        f"organizations/{org}/studies/{study}/series/{series}/instances/{instance}/original.dcm"
    )
    with pytest.raises(InvalidObjectKey):
        imaging_original_key(org, study, series, "1.2.840.113619")  # type: ignore[arg-type]


def test_checksum_encoding_helpers() -> None:
    digest = hashlib.sha256(b"x").hexdigest()
    assert b64_to_hex(hex_to_b64(digest)) == digest
    assert b64_to_hex("abc-3") is None  # composite multipart checksum ignored
    with pytest.raises(ChecksumMismatch):
        hex_to_b64("not-hex")


def test_factory_selects_provider_from_settings(database_url: str, tmp_path: Path) -> None:
    local = build_storage_provider(make_settings(database_url, storage_local_root=str(tmp_path)))
    assert isinstance(local, LocalFilesystemStorageProvider) and local.name == "local"
    s3 = build_storage_provider(
        make_settings(
            database_url,
            storage_provider=StorageProviderName.S3,
            s3_bucket="b",
            s3_endpoint_url="http://127.0.0.1:59000",
            s3_access_key_id="k",
            s3_secret_access_key="s",
        )
    )
    assert isinstance(s3, S3StorageProvider) and s3.name == "s3" and s3.bucket == "b"


@pytest.mark.parametrize(
    "overrides",
    [
        {"storage_provider": "s3"},  # bucket missing
        {"storage_provider": "s3", "s3_bucket": "b", "s3_access_key_id": "only-id"},
    ],
)
def test_s3_settings_are_validated(database_url: str, overrides: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        make_settings(database_url, **overrides)


def test_secret_key_never_appears_in_settings_repr(database_url: str) -> None:
    settings = make_settings(
        database_url, storage_provider="s3", s3_bucket="b", s3_access_key_id="k",
        s3_secret_access_key="super-secret-value",
    )  # fmt: skip
    assert "super-secret-value" not in repr(settings)
    assert "super-secret-value" not in str(settings.model_dump())
