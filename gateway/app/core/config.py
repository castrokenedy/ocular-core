"""Runtime configuration — environment variables only (12-factor).

Secrets (DATABASE_URL) are never hardcoded and never logged. In AWS they are
injected into the task definition from Secrets Manager.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from typing import Annotated

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class StorageProviderName(StrEnum):
    LOCAL = "local"  # development/tests only (refused in staging/production)
    S3 = "s3"  # AWS S3 or any S3-compatible service (MinIO in the Local Lab)


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class AdminAuthMode(StrEnum):
    """How the Admin/Viewer API authenticates the user's bearer token. Chosen explicitly
    per environment: there is no auto-detection and no fallback between modes."""

    JWKS = "jwks"  # local JWT verification: JWKS (RS256/ES256) or a dev HS256 secret
    REMOTE = "remote"  # transitional: the identity provider confirms the token (userinfo)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    # --- service ---------------------------------------------------------
    service_name: str = "ocular-gateway"
    environment: Environment = Field(default=Environment.PRODUCTION, alias="OCULAR_ENV")
    host: str = "0.0.0.0"  # noqa: S104 - container must bind all interfaces
    port: int = 8000
    expose_docs: bool = False

    # --- database --------------------------------------------------------
    database_url: SecretStr
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_timeout_seconds: float = 5.0
    db_connect_timeout_seconds: float = 5.0
    db_statement_timeout_ms: int = 5000
    db_readiness_timeout_seconds: float = 2.0
    # Required when connecting through a transaction-mode pooler (PgBouncer /
    # Supabase Supavisor :6543): prepared statements cannot be cached there.
    db_disable_prepared_statements: bool = False

    # --- logging ---------------------------------------------------------
    log_level: str = "INFO"
    log_format: str = "json"  # json | console

    # --- HTTP ------------------------------------------------------------
    # The connector API is machine-to-machine. Browser access (admin simulator)
    # requires an explicit allowlist; "*" is rejected outside development.
    cors_allow_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)
    max_json_body_bytes: int = 256 * 1024
    graceful_shutdown_seconds: int = 25
    forwarded_allow_ips: str = "127.0.0.1"

    # --- connectors ------------------------------------------------------
    connector_token_prefixes: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["oc_live_"]
    )
    connector_online_window_seconds: int = 180
    connector_offline_after_seconds: int = 3600
    # Credentials issued by the TS adapter carry the single legacy scope "ingest".
    # While true, "ingest" is expanded to the five explicit connector scopes
    # (never to a wildcard). Turn off once every credential has been reissued.
    legacy_ingest_scope_enabled: bool = True
    # Heartbeat gap after which a heartbeat records a `connector.online` domain event.
    connector_reconnect_event_after_seconds: int = 900

    # --- admin API (user JWT issued by the existing identity provider) ----
    # Authentication only answers "who is this user?" (a UUID subject). Organization and
    # role always come from org_members in the OCULAR PostgreSQL (docs/IDENTITY_ARCHITECTURE.md).
    admin_auth_mode: AdminAuthMode = AdminAuthMode.JWKS
    # Supabase Auth: JWKS at <SUPABASE_URL>/auth/v1/.well-known/jwks.json,
    # issuer <SUPABASE_URL>/auth/v1, audience "authenticated".
    admin_jwt_jwks_url: str | None = None
    admin_jwt_issuer: str | None = None
    admin_jwt_audience: str = "authenticated"
    admin_jwt_algorithms: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["RS256", "ES256"]
    )
    # Legacy Supabase projects sign with a shared HS256 secret.
    admin_jwt_hs256_secret: SecretStr | None = None
    admin_jwks_timeout_seconds: float = 3.0
    # REMOTE mode: GET <url> with the bearer token (+ the provider's PUBLIC apikey header,
    # e.g. Supabase's anon key) must answer 200 with {"id": "<uuid>"} == token sub.
    # Never a service-role key or JWT secret: nothing here can mint tokens.
    admin_remote_auth_url: str | None = None
    admin_remote_auth_apikey: SecretStr | None = None
    admin_remote_auth_timeout_seconds: float = 3.0
    admin_remote_auth_cache_ttl_seconds: int = 60
    admin_remote_auth_cache_max_entries: int = 10_000
    # org_members.role values allowed to administer connectors.
    admin_allowed_roles: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["owner", "admin"]
    )

    # --- processing ------------------------------------------------------
    processing_job_max_attempts: int = 5

    # --- object storage (DICOM originals) --------------------------------
    storage_provider: StorageProviderName = StorageProviderName.LOCAL
    storage_local_root: str = ".ocular-storage"
    # After the upload, stream the object back and re-hash it (strongest check;
    # doubles the transfer). The server-side x-amz-checksum-sha256 check always runs.
    storage_verify_readback: bool = False
    s3_endpoint_url: str | None = None  # None = AWS; MinIO: http://minio:9000
    s3_region: str = "us-east-1"
    s3_bucket: str | None = None
    # Unset = default AWS credential chain (IAM task role). Local Lab only sets them.
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    s3_force_path_style: bool = False  # MinIO requires path-style addressing
    s3_server_side_encryption: str | None = None  # AES256 | aws:kms
    s3_sse_kms_key_id: str | None = None
    s3_connect_timeout_seconds: float = 5.0
    # Address embedded in presigned URLs (what browsers can reach). Unset = S3_ENDPOINT_URL.
    s3_presign_endpoint_url: str | None = None
    # --- imaging processing (worker) and Viewer API -----------------------
    imaging_thumbnail_max_dimension: int = 256
    imaging_preview_max_dimension: int = 1024
    imaging_thumbnail_quality: int = 80
    imaging_preview_quality: int = 90
    imaging_worker_poll_seconds: float = 2.0
    imaging_worker_lease_seconds: int = 300
    imaging_worker_heartbeat_seconds: float = 15.0
    imaging_worker_retry_base_seconds: float = 10.0
    imaging_worker_retry_max_seconds: float = 600.0
    viewer_signed_url_ttl_seconds: int = 300
    viewer_page_size_default: int = 50
    viewer_page_size_max: int = 200
    # org_members.role values allowed to use the Viewer API (confirm against real data).
    viewer_allowed_roles: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "owner",
            "admin",
            "member",
            "physician",
            "clinician",
            "doctor",
            "technician",
        ]
    )

    # --- patient association (0007) ---------------------------------------
    # Automatic matching is opt-in (fail-safe while real devices are validated). true =
    # exact MRN lookup feeding the conservative matcher (MATCHED only for one unique
    # identifier without contradicting demographics). false = every new study UNMATCHED;
    # association then only through the explicit, audited manual link.
    patient_matching_enabled: bool = False
    # `python -m app.cli link-study-patient` in staging/production: off unless enabled.
    # The domain service is the same either way; this only gates the local admin CLI.
    patient_link_cli_enabled: bool = False

    # --- DICOM upload from connectors (POST /api/v1/ingestion/dicom-instances) ---
    max_dicom_upload_bytes: int = 1024 * 1024 * 1024  # 1 GiB per instance
    dicom_upload_tmp_dir: str | None = None  # None = system temp dir (tmpfs in the container)
    s3_read_timeout_seconds: float = 60.0

    # --- observability ---------------------------------------------------
    otel_enabled: bool = False

    @field_validator(
        "cors_allow_origins",
        "connector_token_prefixes",
        "admin_jwt_algorithms",
        "admin_allowed_roles",
        "viewer_allowed_roles",
        mode="before",
    )
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator(
        "admin_jwt_jwks_url",
        "admin_jwt_issuer",
        "admin_jwt_hs256_secret",
        "admin_remote_auth_url",
        "admin_remote_auth_apikey",
        "s3_endpoint_url",
        "s3_presign_endpoint_url",
        "s3_bucket",
        "s3_access_key_id",
        "s3_secret_access_key",
        "s3_server_side_encryption",
        "s3_sse_kms_key_id",
        mode="before",
    )
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        # `ADMIN_JWT_HS256_SECRET=` (copied from .env.example) must mean "not configured",
        # never "HS256 with an empty key".
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("log_level")
    @classmethod
    def _upper(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def _production_guards(self) -> Settings:
        if self.environment in (Environment.PRODUCTION, Environment.STAGING):
            if "*" in self.cors_allow_origins:
                raise ValueError("CORS wildcard '*' is not allowed outside development.")
            if self.log_format != "json":
                raise ValueError("LOG_FORMAT must be 'json' in staging/production.")
        # STORAGE_PROVIDER=local in staging/production is refused when the provider is
        # built (LocalFilesystemStorageProvider), not here: the HTTP API does not use storage.
        if self.storage_provider is StorageProviderName.S3 and not self.s3_bucket:
            raise ValueError("S3_BUCKET is required when STORAGE_PROVIDER=s3.")
        if (self.s3_access_key_id is None) != (self.s3_secret_access_key is None):
            raise ValueError("S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY must be set together.")
        if not self.connector_token_prefixes:
            raise ValueError("CONNECTOR_TOKEN_PREFIXES must not be empty.")
        secret = self.admin_jwt_hs256_secret
        if secret is not None and len(secret.get_secret_value()) < 32:
            raise ValueError("ADMIN_JWT_HS256_SECRET must have at least 32 characters.")
        if "none" in {a.lower() for a in self.admin_jwt_algorithms}:
            raise ValueError("ADMIN_JWT_ALGORITHMS must not contain 'none'.")
        if self.connector_offline_after_seconds <= self.connector_online_window_seconds:
            raise ValueError("CONNECTOR_OFFLINE_AFTER_SECONDS must exceed the online window.")
        if self.admin_auth_mode is AdminAuthMode.REMOTE:
            if not self.admin_remote_auth_url:
                raise ValueError("ADMIN_REMOTE_AUTH_URL is required when ADMIN_AUTH_MODE=remote.")
            if self.is_production and not self.admin_remote_auth_url.startswith("https://"):
                raise ValueError("ADMIN_REMOTE_AUTH_URL must use https outside development.")
        if self.admin_remote_auth_timeout_seconds <= 0:
            raise ValueError("ADMIN_REMOTE_AUTH_TIMEOUT_SECONDS must be positive.")
        if self.admin_remote_auth_cache_ttl_seconds < 0:
            raise ValueError("ADMIN_REMOTE_AUTH_CACHE_TTL_SECONDS must not be negative.")
        return self

    @property
    def admin_auth_configured(self) -> bool:
        if self.admin_auth_mode is AdminAuthMode.REMOTE:
            return bool(self.admin_remote_auth_url)
        return bool(self.admin_jwt_issuer) and bool(
            self.admin_jwt_jwks_url or self.admin_jwt_hs256_secret
        )

    @property
    def is_production(self) -> bool:
        return self.environment in (Environment.PRODUCTION, Environment.STAGING)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # populated from the environment
