"""Local filesystem provider — DEVELOPMENT AND TESTS ONLY.

Upload/download targets are `file://` URIs (there is no HTTP upload endpoint).
Refuses to be constructed in staging/production.
"""

from __future__ import annotations

import asyncio
import hashlib
import mimetypes
import os
import shutil
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.storage.base import (
    ChecksumMismatch,
    InvalidObjectKey,
    ObjectAlreadyExists,
    ObjectMetadata,
    TransferTarget,
    validate_object_key,
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


class LocalFilesystemStorageProvider:
    def __init__(self, root: Path, *, environment: str = "development") -> None:
        if environment.lower() in {"production", "staging"}:
            raise RuntimeError("LocalFilesystemStorageProvider is for development/tests only.")
        self._root = root.resolve()

    @property
    def name(self) -> str:
        return "local"

    @property
    def bucket(self) -> str | None:
        return None

    def _path(self, key: str) -> Path:
        validate_object_key(key)
        path = (self._root / key).resolve()
        if not path.is_relative_to(self._root):
            raise InvalidObjectKey("Object key escapes the storage root.")
        return path

    def _put_sync(self, key: str, source: Path, content_type: str, sha256: str) -> ObjectMetadata:
        target = self._path(key)
        if target.exists():
            if _sha256(target) == sha256:
                return self._head_sync(key, target)  # idempotent re-put of identical bytes
            raise ObjectAlreadyExists("Key already holds different content (write-once).")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".upload-")
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            shutil.copyfile(source, tmp)  # the source (original) is only read
            if _sha256(tmp) != sha256:
                raise ChecksumMismatch("Stored bytes do not match the declared SHA-256.")
            try:
                # os.link fails if the target exists → no overwrite race.
                os.link(tmp, target)
            except FileExistsError:
                if _sha256(target) != sha256:
                    raise ObjectAlreadyExists("Key already holds different content.") from None
        finally:
            tmp.unlink(missing_ok=True)
        target.chmod(0o444)  # read-only after the temp link is gone (Windows-safe)
        return self._head_sync(key, target)

    def _head_sync(self, key: str, path: Path) -> ObjectMetadata:
        stat = path.stat()
        return ObjectMetadata(
            key=key,
            size_bytes=stat.st_size,
            content_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
            last_modified=datetime.fromtimestamp(stat.st_mtime, UTC),
            checksum_sha256=_sha256(path),
        )

    async def put_object(
        self, key: str, source: Path, *, content_type: str, sha256: str
    ) -> ObjectMetadata:
        return await asyncio.to_thread(self._put_sync, key, source, content_type, sha256)

    async def create_upload_target(
        self, key: str, *, content_type: str, expires_in_seconds: int
    ) -> TransferTarget:
        path = self._path(key)
        return TransferTarget(
            url=path.as_uri(),
            method="PUT",
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_in_seconds),
            headers={"Content-Type": content_type},
        )

    async def create_download_target(self, key: str, *, expires_in_seconds: int) -> TransferTarget:
        path = self._path(key)
        return TransferTarget(
            url=path.as_uri(),
            method="GET",
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_in_seconds),
        )

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self._path(key).is_file)

    async def head(self, key: str) -> ObjectMetadata | None:
        path = self._path(key)
        if not await asyncio.to_thread(path.is_file):
            return None
        return await asyncio.to_thread(self._head_sync, key, path)

    async def download_to(self, key: str, destination: Path) -> bool:
        path = self._path(key)
        if not await asyncio.to_thread(path.is_file):
            return False
        await asyncio.to_thread(shutil.copyfile, path, destination)
        return True

    async def read_sha256(self, key: str) -> str | None:
        path = self._path(key)
        if not await asyncio.to_thread(path.is_file):
            return None
        return await asyncio.to_thread(_sha256, path)

    async def delete(self, key: str) -> None:
        path = self._path(key)

        def _delete() -> None:
            if path.exists():
                path.chmod(0o644)
                path.unlink()

        await asyncio.to_thread(_delete)
