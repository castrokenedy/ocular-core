"""Outbound HTTPS client for the Ocular Gateway (the connector always dials out).

Protocol (Sprint 04D):
    GET  /api/v1/connectors/me                 identity (organization/connector ids)
    POST /api/v1/ingestion/dicom-instances     raw Part 10 body, application/dicom,
                                               X-Content-SHA256, X-Correlation-ID=<item id>
Outcomes are classified for the sync worker; the token is read per request
(file or env) and never logged, stored or put in an exception message.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

import httpx

from ocular_connector.config import ConnectorSettings

UPLOAD_PATH = "/api/v1/ingestion/dicom-instances"
IDENTITY_PATH = "/api/v1/connectors/me"


class Verdict(StrEnum):
    SYNCED = "synced"  # stored or idempotent duplicate
    RETRY = "retry"  # transient (offline, 5xx, 429, auth to be fixed)
    QUARANTINE = "quarantine"  # the Gateway will never accept these bytes as they are


@dataclass(frozen=True, slots=True)
class UploadResult:
    verdict: Verdict
    code: str
    http_status: int | None = None
    duplicated: bool = False
    remote_instance_id: str | None = None
    organization_id: str | None = None


@dataclass(frozen=True, slots=True)
class Identity:
    organization_id: str
    connector_id: str


class NoCredentials(RuntimeError):
    pass


_QUARANTINE_CODES = {"DICOM_INSTANCE_CONFLICT", "DICOM_SERIES_CONFLICT", "DICOM_INVALID"}


def _error_code(response: httpx.Response) -> str:
    try:
        body = response.json()
        return str(body["error"]["code"])
    except (ValueError, KeyError, TypeError):
        return f"HTTP_{response.status_code}"


class GatewayClient:
    def __init__(self, settings: ConnectorSettings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        verify: Any = (
            str(settings.connector_gateway_ca_bundle)
            if settings.connector_gateway_ca_bundle
            else True  # TLS verification cannot be disabled
        )
        self._client = httpx.Client(
            base_url=settings.connector_gateway_url.rstrip("/"),
            timeout=settings.connector_http_timeout_seconds,
            verify=verify,
            transport=transport,
            headers={"User-Agent": "ocular-connector/0.1"},
        )

    def close(self) -> None:
        self._client.close()

    def _auth(self) -> dict[str, str]:
        token = self.settings.read_token()
        if not token:
            raise NoCredentials("Connector token is not configured.")
        return {"Authorization": f"Bearer {token}"}

    def identify(self) -> Identity:
        response = self._client.get(IDENTITY_PATH, headers=self._auth())
        response.raise_for_status()
        body = response.json()
        return Identity(str(body["organizationId"]), str(body["connectorId"]))

    def upload(
        self, path: Path, *, sha256: str, size_bytes: int, correlation_id: str
    ) -> UploadResult:
        try:
            headers = {
                **self._auth(),
                "Content-Type": "application/dicom",
                "Content-Length": str(size_bytes),
                "X-Content-SHA256": sha256,
                "X-Correlation-ID": correlation_id,
            }
        except NoCredentials:
            return UploadResult(Verdict.RETRY, "NO_CREDENTIALS")
        try:
            with path.open("rb") as body:
                response = self._client.post(UPLOAD_PATH, content=body, headers=headers)
        except httpx.TimeoutException:
            return UploadResult(Verdict.RETRY, "GATEWAY_TIMEOUT")
        except httpx.TransportError as exc:
            return UploadResult(Verdict.RETRY, f"GATEWAY_UNREACHABLE:{type(exc).__name__}")

        status = response.status_code
        if status in (200, 201):
            body = response.json()
            return UploadResult(
                Verdict.SYNCED,
                "DUPLICATE" if body.get("duplicated") else "STORED",
                status,
                duplicated=bool(body.get("duplicated")),
                remote_instance_id=body.get("instanceId"),
                organization_id=body.get("organizationId"),
            )
        code = _error_code(response)
        if code in _QUARANTINE_CODES or status == 413:
            return UploadResult(Verdict.QUARANTINE, code, status)
        # 400 (e.g. checksum mismatch in transit), 401/403 (credential), 429, 5xx
        return UploadResult(Verdict.RETRY, code, status)
