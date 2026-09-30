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


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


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
    # org_members.role values allowed to administer connectors.
    admin_allowed_roles: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["owner", "admin"]
    )

    # --- processing ------------------------------------------------------
    processing_job_max_attempts: int = 5

    # --- observability ---------------------------------------------------
    otel_enabled: bool = False

    @field_validator(
        "cors_allow_origins",
        "connector_token_prefixes",
        "admin_jwt_algorithms",
        "admin_allowed_roles",
        mode="before",
    )
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator(
        "admin_jwt_jwks_url", "admin_jwt_issuer", "admin_jwt_hs256_secret", mode="before"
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
        if not self.connector_token_prefixes:
            raise ValueError("CONNECTOR_TOKEN_PREFIXES must not be empty.")
        secret = self.admin_jwt_hs256_secret
        if secret is not None and len(secret.get_secret_value()) < 32:
            raise ValueError("ADMIN_JWT_HS256_SECRET must have at least 32 characters.")
        if "none" in {a.lower() for a in self.admin_jwt_algorithms}:
            raise ValueError("ADMIN_JWT_ALGORITHMS must not contain 'none'.")
        if self.connector_offline_after_seconds <= self.connector_online_window_seconds:
            raise ValueError("CONNECTOR_OFFLINE_AFTER_SECONDS must exceed the online window.")
        return self

    @property
    def admin_auth_configured(self) -> bool:
        return bool(self.admin_jwt_issuer) and bool(
            self.admin_jwt_jwks_url or self.admin_jwt_hs256_secret
        )

    @property
    def is_production(self) -> bool:
        return self.environment in (Environment.PRODUCTION, Environment.STAGING)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # populated from the environment
