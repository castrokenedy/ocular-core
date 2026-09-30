"""Object storage abstraction.

The domain never imports boto3 nor the Supabase SDK. Providers:
  * LocalFilesystemStorageProvider — development/tests ONLY (this package)
  * S3StorageProvider — planned: presigned PUT/GET, SSE-KMS, `If-None-Match: *`
    for write-once originals, `x-amz-checksum-sha256`, optional Object Lock.

Keys are internal and technical: built only from UUIDs (tenant, session,
object) and a fixed suffix. Patient names, CPF, file names or any human text
never appear in a key, and keys are validated against path traversal.

Originals are immutable: `put_object` is write-once — writing an existing key
succeeds only if the content is byte-identical (same SHA-256), otherwise it fails.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

_SEGMENT = re.compile(r"^[A-Za-z0-9._\-]{1,200}$")


class InvalidObjectKey(ValueError):
    pass


class ObjectAlreadyExists(Exception):
    """Write-once violation: the key exists with different content."""


class ChecksumMismatch(Exception):
    """The bytes written do not match the declared SHA-256."""


@dataclass(frozen=True, slots=True)
class TransferTarget:
    """Where/how a client uploads or downloads an object (e.g. a presigned URL)."""

    url: str
    method: str
    expires_at: datetime
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ObjectMetadata:
    key: str
    size_bytes: int
    content_type: str | None
    last_modified: datetime
    checksum_sha256: str | None = None


class ObjectStorageProvider(Protocol):
    async def put_object(
        self, key: str, source: Path, *, content_type: str, sha256: str
    ) -> ObjectMetadata: ...

    async def create_upload_target(
        self, key: str, *, content_type: str, expires_in_seconds: int
    ) -> TransferTarget: ...

    async def create_download_target(
        self, key: str, *, expires_in_seconds: int
    ) -> TransferTarget: ...

    async def exists(self, key: str) -> bool: ...

    async def head(self, key: str) -> ObjectMetadata | None: ...

    async def delete(self, key: str) -> None: ...


def validate_object_key(key: str) -> str:
    parts = key.split("/")
    if not parts or any(not _SEGMENT.match(p) or p in {".", ".."} for p in parts):
        raise InvalidObjectKey("Object key contains an invalid segment.")
    return key


def original_object_key(
    organization_id: uuid.UUID, session_id: uuid.UUID, object_id: uuid.UUID
) -> str:
    """Key of an immutable DICOM original. Only UUIDs — typed, so free text cannot leak in."""
    for value in (organization_id, session_id, object_id):
        if not isinstance(value, uuid.UUID):
            raise InvalidObjectKey("Object key components must be UUIDs.")
    return validate_object_key(
        f"organizations/{organization_id}/ingestion/{session_id}/originals/{object_id}.dcm"
    )
