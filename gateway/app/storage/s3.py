"""S3-compatible object storage (AWS S3 in the cloud, MinIO in the Local Lab).

Guarantees for immutable originals:

  * write-once: `PutObject` with `If-None-Match: *` — the server refuses to
    replace an existing key (412). A retry with byte-identical content (same
    SHA-256) is treated as success; different content → ObjectAlreadyExists.
    There is no HEAD-then-PUT race.
  * integrity: the SHA-256 computed by the Gateway is sent as
    `x-amz-checksum-sha256`; the server recomputes it and rejects the upload on
    mismatch. After the upload, HEAD (ChecksumMode=ENABLED) must report the same
    checksum and size. `read_sha256` streams the object back for a full check.
    The ETag is never used as a checksum (it is not SHA-256, and not even MD5
    for multipart/SSE-KMS objects).
  * the hex SHA-256 is also stored as user metadata (`x-amz-meta-sha256`) for
    tools that do not expose additional checksums.

boto3 is synchronous; calls run in a worker thread (`asyncio.to_thread`). The
client is thread-safe. Credentials: explicit keys (Local Lab) or, when absent,
the default AWS chain (IAM task role on ECS). Nothing here is logged with
secrets or object content.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.storage.base import (
    ChecksumMismatch,
    ObjectAlreadyExists,
    ObjectMetadata,
    StorageError,
    StorageUnavailable,
    TransferTarget,
    validate_object_key,
)

if TYPE_CHECKING:
    from mypy_boto3_s3.client import S3Client

CHUNK_SIZE = 1024 * 1024
_NOT_FOUND = {"404", "NoSuchKey", "NotFound"}
_EXISTS = {"PreconditionFailed", "412"}
_CONCURRENT_WRITE = {"ConditionalRequestConflict", "409"}
_BAD_CHECKSUM = {"BadDigest", "XAmzContentChecksumMismatch", "InvalidDigest"}
_TRANSIENT = {"SlowDown", "RequestTimeout", "ServiceUnavailable", "InternalError", "Throttling"}


def hex_to_b64(sha256_hex: str) -> str:
    try:
        return base64.b64encode(bytes.fromhex(sha256_hex)).decode("ascii")
    except ValueError:
        raise ChecksumMismatch("Declared SHA-256 is not a hex digest.") from None


def b64_to_hex(value: str) -> str | None:
    # Full-object checksums only; composite ("<b64>-<parts>") values are ignored.
    if "-" in value:
        return None
    try:
        return base64.b64decode(value, validate=True).hex()
    except (binascii.Error, ValueError):
        return None


def _code(exc: ClientError) -> str:
    error = exc.response.get("Error", {})
    return str(error.get("Code") or exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode"))


class S3StorageProvider:
    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        force_path_style: bool = False,
        server_side_encryption: str | None = None,
        sse_kms_key_id: str | None = None,
        connect_timeout_seconds: float = 5.0,
        read_timeout_seconds: float = 60.0,
        max_attempts: int = 3,
        client: S3Client | None = None,
        presign_endpoint_url: str | None = None,
    ) -> None:
        if not bucket:
            raise ValueError("S3 bucket is required.")
        self._bucket = bucket
        self._sse = server_side_encryption
        self._sse_kms_key_id = sse_kms_key_id
        self._client: S3Client = client or boto3.session.Session().client(
            "s3",
            region_name=region,
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path" if force_path_style else "auto"},
                connect_timeout=connect_timeout_seconds,
                read_timeout=read_timeout_seconds,
                retries={"max_attempts": max_attempts, "mode": "standard"},
                # We send our own SHA-256; do not add default CRC32 trailers.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

        # Presigned URLs embed the host they were signed for: inside Docker the API talks
        # to http://minio:9000 while browsers need the published address.
        self._presign_client: S3Client = self._client
        if presign_endpoint_url:
            self._presign_client = boto3.session.Session().client(
                "s3",
                region_name=region,
                endpoint_url=presign_endpoint_url,
                aws_access_key_id=access_key_id,
                aws_secret_access_key=secret_access_key,
                config=Config(
                    signature_version="s3v4",
                    s3={"addressing_style": "path" if force_path_style else "auto"},
                ),
            )

    @property
    def name(self) -> str:
        return "s3"

    @property
    def bucket(self) -> str:
        return self._bucket

    # ------------------------------------------------------------ helpers

    async def _call(self, fn: Any, /, **kwargs: Any) -> Any:
        try:
            return await asyncio.to_thread(fn, **kwargs)
        except BotoCoreError as exc:  # connection refused, timeout, DNS...
            raise StorageUnavailable(
                f"Object storage unavailable ({type(exc).__name__})."
            ) from None

    def _metadata(self, key: str, response: dict[str, Any]) -> ObjectMetadata:
        checksum = None
        if response.get("ChecksumSHA256"):
            checksum = b64_to_hex(str(response["ChecksumSHA256"]))
        if checksum is None:
            checksum = (response.get("Metadata") or {}).get("sha256")
        last_modified = response.get("LastModified") or datetime.now(UTC)
        return ObjectMetadata(
            key=key,
            size_bytes=int(response.get("ContentLength", 0)),
            content_type=response.get("ContentType"),
            last_modified=last_modified,
            checksum_sha256=checksum,
        )

    def _server_error(self, exc: ClientError) -> StorageError:
        """5xx/throttling → StorageUnavailable (retry); anything else (AccessDenied,
        NoSuchBucket...) is a configuration problem and is not retried."""
        code = _code(exc)
        status = int(exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0) or 0)
        if status >= 500 or code in _TRANSIENT:
            return StorageUnavailable(f"Object storage unavailable ({code}, HTTP {status}).")
        return StorageError(f"Object storage refused the request ({code}, HTTP {status}).")

    # ------------------------------------------------------------ protocol

    async def put_object(
        self, key: str, source: Path, *, content_type: str, sha256: str
    ) -> ObjectMetadata:
        validate_object_key(key)
        size = (await asyncio.to_thread(source.stat)).st_size
        extra: dict[str, Any] = {}
        if self._sse:
            extra["ServerSideEncryption"] = self._sse
            if self._sse_kms_key_id:
                extra["SSEKMSKeyId"] = self._sse_kms_key_id

        def _put() -> None:
            with source.open("rb") as body:  # the original is only read
                self._client.put_object(
                    Bucket=self._bucket,
                    Key=key,
                    Body=body,
                    ContentLength=size,
                    ContentType=content_type,
                    ChecksumAlgorithm="SHA256",
                    ChecksumSHA256=hex_to_b64(sha256),
                    IfNoneMatch="*",
                    Metadata={"sha256": sha256},
                    **extra,
                )

        try:
            await self._call(_put)
        except ClientError as exc:
            code = _code(exc)
            if code in _BAD_CHECKSUM:
                raise ChecksumMismatch("Stored bytes do not match the declared SHA-256.") from None
            if code in _EXISTS | _CONCURRENT_WRITE:
                existing = await self.head(key)
                if existing is not None and existing.checksum_sha256 == sha256:
                    return existing  # idempotent re-put of identical bytes
                if existing is None:  # concurrent writer not finished yet — retry later
                    raise StorageUnavailable("Concurrent write in progress for this key.") from None
                raise ObjectAlreadyExists(
                    "Key already holds different content (write-once)."
                ) from None
            raise self._server_error(exc) from None

        stored = await self.head(key)
        if stored is None:
            raise StorageUnavailable("Object not visible after upload.")
        if stored.checksum_sha256 != sha256 or stored.size_bytes != size:
            raise ChecksumMismatch("Stored object does not match the declared SHA-256/size.")
        return stored

    async def head(self, key: str) -> ObjectMetadata | None:
        validate_object_key(key)
        try:
            response = await self._call(
                self._client.head_object, Bucket=self._bucket, Key=key, ChecksumMode="ENABLED"
            )
        except ClientError as exc:
            if _code(exc) in _NOT_FOUND:
                return None
            raise self._server_error(exc) from None
        return self._metadata(key, response)

    async def exists(self, key: str) -> bool:
        return await self.head(key) is not None

    async def read_sha256(self, key: str) -> str | None:
        validate_object_key(key)

        def _read() -> str | None:
            try:
                response = self._client.get_object(Bucket=self._bucket, Key=key)
            except ClientError as exc:
                if _code(exc) in _NOT_FOUND:
                    return None
                raise
            digest = hashlib.sha256()
            body = response["Body"]
            try:
                for chunk in body.iter_chunks(CHUNK_SIZE):
                    digest.update(chunk)
            finally:
                body.close()
            return digest.hexdigest()

        try:
            result: str | None = await self._call(_read)
        except ClientError as exc:
            raise self._server_error(exc) from None
        return result

    async def download_to(self, key: str, destination: Path) -> bool:
        validate_object_key(key)

        def _download() -> bool:
            try:
                response = self._client.get_object(Bucket=self._bucket, Key=key)
            except ClientError as exc:
                if _code(exc) in _NOT_FOUND:
                    return False
                raise
            body = response["Body"]
            try:
                with destination.open("wb") as handle:
                    for chunk in body.iter_chunks(CHUNK_SIZE):
                        handle.write(chunk)
            finally:
                body.close()
            return True

        try:
            found: bool = await self._call(_download)
        except ClientError as exc:
            raise self._server_error(exc) from None
        return found

    async def delete(self, key: str) -> None:
        validate_object_key(key)
        try:
            await self._call(self._client.delete_object, Bucket=self._bucket, Key=key)
        except ClientError as exc:
            raise self._server_error(exc) from None

    async def create_upload_target(
        self, key: str, *, content_type: str, expires_in_seconds: int
    ) -> TransferTarget:
        validate_object_key(key)
        url = await self._call(
            self._presign_client.generate_presigned_url,
            ClientMethod="put_object",
            Params={"Bucket": self._bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=expires_in_seconds,
        )
        return TransferTarget(
            url=str(url),
            method="PUT",
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_in_seconds),
            # The client must send these; If-None-Match keeps the upload write-once.
            headers={"Content-Type": content_type, "If-None-Match": "*"},
        )

    async def create_download_target(self, key: str, *, expires_in_seconds: int) -> TransferTarget:
        validate_object_key(key)
        url = await self._call(
            self._presign_client.generate_presigned_url,
            ClientMethod="get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=expires_in_seconds,
        )
        return TransferTarget(
            url=str(url),
            method="GET",
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_in_seconds),
        )
