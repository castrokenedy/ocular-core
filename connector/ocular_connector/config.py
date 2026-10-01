"""Connector configuration — environment variables only.

Development defaults exist so the Local Lab works out of the box; staging/
production refuse the unsafe ones (plain HTTP, open AE policy).
The connector token is never stored in SQLite: it comes from CONNECTOR_TOKEN or,
preferably, CONNECTOR_TOKEN_FILE (Docker/K8s secret), re-read on every use so a
rotated secret is picked up without a restart.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DICOM_AE_TITLE_MAX = 16


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class ConnectorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    environment: Environment = Field(default=Environment.PRODUCTION, alias="OCULAR_ENV")
    service_name: str = "ocular-connector"
    log_level: str = "INFO"
    log_format: str = "json"

    # --- DIMSE (LAN only) --------------------------------------------------
    connector_ae_title: str = "OCULAR_CONNECTOR"
    connector_dicom_host: str = "0.0.0.0"  # noqa: S104 - SCP listens on the clinic LAN
    connector_dicom_port: int = 11112
    # Calling AE Titles allowed to associate. Empty = any, which is refused in
    # staging/production unless CONNECTOR_ALLOW_ANY_CALLING_AE=true (explicit).
    connector_allowed_calling_aets: Annotated[list[str], NoDecode] = Field(default_factory=list)
    connector_allow_any_calling_ae: bool = False
    connector_dimse_timeout_seconds: float = 30.0
    connector_network_timeout_seconds: float = 60.0
    connector_max_pdu_bytes: int = 16384 * 4
    # Simultaneous associations (pynetdicom default is 10; extra ones are rejected
    # transiently with "local limit exceeded" and the modality retries).
    connector_max_associations: int = 32

    # --- durable spool ------------------------------------------------------
    connector_data_dir: Path = Path("/var/lib/ocular-connector")
    connector_min_free_disk_bytes: int = 1024 * 1024 * 1024  # 1 GiB
    connector_max_instance_bytes: int = 1024 * 1024 * 1024  # 1 GiB (Gateway limit)
    # None = keep synced originals forever (default). Only SYNCED items older
    # than this are ever deleted; unsynced items never are.
    connector_retention_days: float | None = None

    # --- cloud sync (outbound only) ------------------------------------------
    connector_gateway_url: str = "http://127.0.0.1:8000"
    connector_token: SecretStr | None = None
    connector_token_file: Path | None = None
    connector_gateway_ca_bundle: Path | None = None  # private CA; never "verify=False"
    connector_http_timeout_seconds: float = 60.0
    connector_sync_poll_seconds: float = 5.0
    connector_sync_backoff_base_seconds: float = 2.0
    connector_sync_backoff_max_seconds: float = 300.0
    connector_sync_max_attempts: int = 0  # 0 = unlimited (offline-first: never give up)
    connector_sync_batch_size: int = 20

    # --- local health (LAN / localhost only) -----------------------------------
    connector_health_host: str = "127.0.0.1"
    connector_health_port: int = 8081

    @field_validator("connector_allowed_calling_aets", mode="before")
    @classmethod
    def _split_aets(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("connector_token", "connector_token_file", "connector_gateway_ca_bundle",
                     "connector_retention_days", mode="before")  # fmt: skip
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("log_level")
    @classmethod
    def _upper(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def _guards(self) -> ConnectorSettings:
        aets = [self.connector_ae_title, *self.connector_allowed_calling_aets]
        for aet in aets:
            if not aet or len(aet) > DICOM_AE_TITLE_MAX or not aet.isprintable() or "\\" in aet:
                raise ValueError("AE titles must be 1-16 printable characters without '\\'.")
        scheme = urlparse(self.connector_gateway_url).scheme
        if scheme not in {"http", "https"}:
            raise ValueError("CONNECTOR_GATEWAY_URL must be an http(s) URL.")
        if self.is_production:
            if scheme != "https":
                raise ValueError("CONNECTOR_GATEWAY_URL must use HTTPS in staging/production.")
            if not self.connector_allowed_calling_aets and not self.connector_allow_any_calling_ae:
                raise ValueError(
                    "Set CONNECTOR_ALLOWED_CALLING_AETS (or CONNECTOR_ALLOW_ANY_CALLING_AE=true "
                    "explicitly) in staging/production."
                )
            if self.log_format != "json":
                raise ValueError("LOG_FORMAT must be 'json' in staging/production.")
        if self.connector_min_free_disk_bytes < 0:
            raise ValueError("CONNECTOR_MIN_FREE_DISK_BYTES must be >= 0.")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment in (Environment.PRODUCTION, Environment.STAGING)

    @property
    def spool_dir(self) -> Path:
        return self.connector_data_dir / "spool"

    @property
    def quarantine_dir(self) -> Path:
        return self.connector_data_dir / "quarantine"

    @property
    def state_dir(self) -> Path:
        return self.connector_data_dir / "state"

    @property
    def database_path(self) -> Path:
        return self.state_dir / "connector.sqlite3"

    def read_token(self) -> str | None:
        """Current token (file wins over env). Never cached, never logged."""
        if self.connector_token_file is not None:
            try:
                token = self.connector_token_file.read_text(encoding="utf-8").strip()
            except OSError:
                return None
            return token or None
        if self.connector_token is not None:
            return self.connector_token.get_secret_value().strip() or None
        return None
