"""Connector test fixtures: real pynetdicom associations on localhost, real SQLite,
real filesystem. The Gateway is faked with httpx.MockTransport unless a test
needs the real one (tests/test_offline_e2e.py)."""

from __future__ import annotations

import contextlib
import socket
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from ocular_connector.app import ConnectorApp
from ocular_connector.config import ConnectorSettings
from ocular_connector.devtools import generate_test_dicom

SENDER = "OCULAR_SENDER"
TOKEN = "oc_live_TESTTOKEN-must-never-appear-in-logs-0123456789"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def make_settings(data_dir: Path, **overrides: Any) -> ConnectorSettings:
    values: dict[str, Any] = {
        "OCULAR_ENV": "test",
        "connector_data_dir": data_dir,
        "connector_dicom_host": "127.0.0.1",
        "connector_dicom_port": 0,
        "connector_health_port": 0,
        "connector_allowed_calling_aets": [SENDER],
        "connector_min_free_disk_bytes": 0,
        "connector_gateway_url": "http://gateway.test",
        "connector_token": TOKEN,
        "connector_sync_poll_seconds": 0.1,
        "connector_sync_backoff_base_seconds": 0.05,
        "connector_sync_backoff_max_seconds": 0.2,
        "connector_dimse_timeout_seconds": 10,
        "log_format": "json",
    }
    values.update(overrides)
    return ConnectorSettings(**values)


class FakeGateway:
    """In-memory Gateway for the sync protocol (httpx.MockTransport)."""

    def __init__(self) -> None:
        self.online = False
        self.uploads: list[dict[str, Any]] = []
        self.stored: dict[str, str] = {}  # sop uid → sha256 (per this fake tenant)
        self.forced: tuple[int, str] | None = None
        self.auth_headers: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if not self.online:
            raise httpx.ConnectError("gateway offline", request=request)
        self.auth_headers.append(request.headers.get("authorization", ""))
        if request.url.path == "/api/v1/connectors/me":
            return httpx.Response(
                200, json={"organizationId": "org-test", "connectorId": "conn-test"}
            )
        body = request.read()
        self.uploads.append({"headers": dict(request.headers), "size": len(body)})
        if self.forced is not None:
            status, code = self.forced
            return httpx.Response(status, json={"error": {"code": code, "message": "x"}})
        import hashlib

        from ocular_connector.intake import inspect_payload

        sha = hashlib.sha256(body).hexdigest()
        assert sha == request.headers["x-content-sha256"]
        sop = inspect_payload(body, None).sop_instance_uid
        if sop in self.stored and self.stored[sop] != sha:
            return httpx.Response(
                409, json={"error": {"code": "DICOM_INSTANCE_CONFLICT", "message": "x"}}
            )
        duplicated = sop in self.stored
        self.stored[sop] = sha
        return httpx.Response(
            200 if duplicated else 201,
            json={"status": "duplicate" if duplicated else "stored", "duplicated": duplicated,
                  "instanceId": f"inst-{sop[-6:]}", "organizationId": "org-test"},
        )  # fmt: skip


@pytest.fixture
def gateway() -> FakeGateway:
    return FakeGateway()


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "connector-data"


@pytest.fixture
def start_app(data_dir: Path, gateway: FakeGateway) -> Iterator[Callable[..., ConnectorApp]]:
    started: list[ConnectorApp] = []

    def _start(**overrides: Any) -> ConnectorApp:
        app = ConnectorApp(
            make_settings(data_dir, **overrides), transport=httpx.MockTransport(gateway)
        )
        app.start()
        started.append(app)
        return app

    yield _start
    for app in started:
        with contextlib.suppress(Exception):  # already stopped by the test
            app.stop()


@pytest.fixture
def dcm(tmp_path: Path) -> Path:
    return generate_test_dicom(tmp_path / "in" / "exam.dcm")
