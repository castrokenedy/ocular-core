"""Builds the configured ObjectStorageProvider (STORAGE_PROVIDER)."""

from __future__ import annotations

from pathlib import Path

from app.core.config import Settings, StorageProviderName
from app.storage.base import ObjectStorageProvider
from app.storage.local import LocalFilesystemStorageProvider


def build_storage_provider(settings: Settings) -> ObjectStorageProvider:
    if settings.storage_provider is StorageProviderName.S3:
        from app.storage.s3 import S3StorageProvider  # boto3 only when S3 is configured

        assert settings.s3_bucket  # noqa: S101 - enforced by Settings validation
        return S3StorageProvider(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url,
            access_key_id=(
                settings.s3_access_key_id.get_secret_value() if settings.s3_access_key_id else None
            ),
            secret_access_key=(
                settings.s3_secret_access_key.get_secret_value()
                if settings.s3_secret_access_key
                else None
            ),
            force_path_style=settings.s3_force_path_style,
            server_side_encryption=settings.s3_server_side_encryption,
            sse_kms_key_id=settings.s3_sse_kms_key_id,
            connect_timeout_seconds=settings.s3_connect_timeout_seconds,
            read_timeout_seconds=settings.s3_read_timeout_seconds,
            presign_endpoint_url=settings.s3_presign_endpoint_url,
        )
    return LocalFilesystemStorageProvider(
        Path(settings.storage_local_root), environment=settings.environment.value
    )
