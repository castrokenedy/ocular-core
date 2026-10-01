"""Sync worker (fake Gateway), retry/backoff, cloud status vs readiness, health HTTP,
configuration guards, token and PHI never logged."""

from __future__ import annotations

import io
import json
import logging
import random
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

import pydicom
import pytest

from ocular_connector.app import ConnectorApp
from ocular_connector.config import ConnectorSettings
from ocular_connector.devtools import SYNTHETIC_PHI, generate_test_dicom, send_dicom
from ocular_connector.logs import JsonFormatter
from ocular_connector.spooldb import State
from ocular_connector.sync import backoff_seconds
from tests.conftest import SENDER, TOKEN, FakeGateway, make_settings


def _store(app: ConnectorApp, *paths: Path) -> None:
    result = send_dicom(list(paths), host="127.0.0.1", port=app.listener.port,
                        called_aet="OCULAR_CONNECTOR", calling_aet=SENDER)  # fmt: skip
    assert result.store_statuses == [0] * len(paths)


def wait_for(predicate: Callable[[], bool], timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("condition not reached")


def states(app: ConnectorApp) -> list[State]:
    return [i.state for i in app.db.all_items()]


# ------------------------------------------------------------ sync


def test_offline_gateway_retries_with_backoff_then_syncs(
    start_app: Callable[..., ConnectorApp], gateway: FakeGateway, dcm: Path
) -> None:
    app = start_app()
    _store(app, dcm)  # ACK without any cloud
    wait_for(lambda: app.db.all_items()[0].attempt_count >= 2)
    item = app.db.all_items()[0]
    assert item.state in (State.RETRY, State.UPLOADING)
    assert item.last_error_code and item.last_error_code.startswith(
        ("GATEWAY_UNREACHABLE", "IDENTITY")
    )
    assert app.sync.cloud.snapshot()["state"] == "degraded"
    ready, body = app.ready()
    assert ready is True and body["cloud"]["state"] == "degraded"  # cloud never blocks receiving

    gateway.online = True
    wait_for(lambda: states(app) == [State.SYNCED])
    synced = app.db.all_items()[0]
    assert synced.synced_at and synced.remote_instance_id
    assert synced.organization_id == "org-test" and synced.connector_id == "conn-test"
    assert app.sync.cloud.snapshot()["state"] == "connected"
    upload = gateway.uploads[-1]["headers"]
    assert upload["content-type"] == "application/dicom"
    assert upload["x-content-sha256"] == synced.sha256
    assert upload["x-correlation-id"] == synced.id
    assert all(h == f"Bearer {TOKEN}" for h in gateway.auth_headers)


def test_cloud_down_does_not_stop_local_receiving(
    start_app: Callable[..., ConnectorApp], tmp_path: Path
) -> None:
    app = start_app()
    files = [generate_test_dicom(tmp_path / f"{n}.dcm") for n in range(5)]
    _store(app, *files)
    assert len(app.db.all_items()) == 5
    assert all(s is not State.SYNCED for s in states(app))


@pytest.mark.parametrize(
    ("status", "code", "reason"),
    [
        (409, "DICOM_INSTANCE_CONFLICT", "gateway:DICOM_INSTANCE_CONFLICT"),
        (409, "DICOM_SERIES_CONFLICT", "gateway:DICOM_SERIES_CONFLICT"),
        (422, "DICOM_INVALID", "gateway:DICOM_INVALID"),
    ],
)
def test_gateway_rejections_are_quarantined_not_retried(
    start_app: Callable[..., ConnectorApp], gateway: FakeGateway, dcm: Path,
    status: int, code: str, reason: str, data_dir: Path,
) -> None:  # fmt: skip
    gateway.online, gateway.forced = True, (status, code)
    app = start_app()
    _store(app, dcm)
    wait_for(lambda: states(app) == [State.QUARANTINED])
    item = app.db.all_items()[0]
    assert item.quarantine_reason == reason
    assert (data_dir / item.local_path).is_file()
    time.sleep(0.4)
    assert len(gateway.uploads) == 1  # no retry storm


@pytest.mark.parametrize(
    ("status", "code"), [(401, "CONNECTOR_UNAUTHORIZED"), (503, "STORAGE_UNAVAILABLE")]
)
def test_auth_and_server_errors_are_retried(
    start_app: Callable[..., ConnectorApp], gateway: FakeGateway, dcm: Path, status: int, code: str
) -> None:
    gateway.online, gateway.forced = True, (status, code)
    app = start_app()
    _store(app, dcm)
    wait_for(lambda: len(gateway.uploads) >= 2)
    item = app.db.all_items()[0]
    assert item.state in (State.RETRY, State.UPLOADING) and item.last_error_code == code
    gateway.forced = None
    wait_for(lambda: states(app) == [State.SYNCED])


def test_gateway_duplicate_replay_is_synced(
    start_app: Callable[..., ConnectorApp], gateway: FakeGateway, dcm: Path
) -> None:
    gateway.online = True
    sop = str(pydicom.dcmread(dcm, stop_before_pixels=True).SOPInstanceUID)
    app = start_app()
    _store(app, dcm)
    wait_for(lambda: states(app) == [State.SYNCED])
    # simulate a previous connector installation having uploaded it already
    gateway.stored[sop] = app.db.all_items()[0].sha256 or ""
    app.stop()
    app2 = start_app()
    with app2.db.transaction() as conn:
        app2.db.transition(conn, app2.db.all_items()[0].id, State.STORED)
    app2.sync.wake()
    wait_for(lambda: states(app2) == [State.SYNCED])
    assert app2.db.item_events(app2.db.all_items()[0].id)[-1]["code"] == "duplicate"


def test_no_credentials_degrades_but_keeps_receiving(
    start_app: Callable[..., ConnectorApp], gateway: FakeGateway, dcm: Path
) -> None:
    gateway.online = True
    app = start_app(connector_token=None)
    _store(app, dcm)
    wait_for(lambda: app.sync.cloud.snapshot()["last_error_code"] == "NO_CREDENTIALS")
    assert app.ready()[0] is True
    assert states(app)[0] is not State.SYNCED


def test_token_file_is_read_per_use(tmp_path: Path) -> None:
    token_file = tmp_path / "token"
    settings = make_settings(tmp_path / "d", connector_token=None, connector_token_file=token_file)
    assert settings.read_token() is None
    token_file.write_text("oc_live_ROTATED\n")
    assert settings.read_token() == "oc_live_ROTATED"


def test_backoff_is_exponential_with_jitter_and_capped() -> None:
    rng = random.Random(7)
    for attempt in range(1, 12):
        delay = min(300.0, 2.0 * 2 ** (attempt - 1))
        value = backoff_seconds(attempt, base=2.0, maximum=300.0, rng=rng)
        assert delay / 2 <= value <= delay
    samples = {round(backoff_seconds(5, base=2, maximum=300), 6) for _ in range(20)}
    assert len(samples) > 1  # jitter


def test_max_attempts_limit_quarantines(
    start_app: Callable[..., ConnectorApp], dcm: Path, gateway: FakeGateway
) -> None:
    gateway.online, gateway.forced = True, (503, "STORAGE_UNAVAILABLE")
    app = start_app(connector_sync_max_attempts=2)
    _store(app, dcm)
    wait_for(lambda: states(app) == [State.QUARANTINED])
    assert app.db.all_items()[0].quarantine_reason == "sync_attempts_exhausted"


# ------------------------------------------------------------ health


def _get(port: int, path: str) -> tuple[int, dict[str, object]]:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_health_live_and_ready(start_app: Callable[..., ConnectorApp], dcm: Path) -> None:
    app = start_app()
    assert app.health is not None
    assert _get(app.health.port, "/health/live") == (200, {"status": "live", "version": "0.1.0"})
    _store(app, dcm)
    status, body = _get(app.health.port, "/health/ready")
    assert status == 200 and body["status"] == "ready"
    metrics = body["metrics"]
    assert isinstance(metrics, dict)
    assert metrics["spool_item_count"] == 1 and metrics["spool_bytes"] > 0
    assert metrics["free_disk_bytes"] > 0 and "oldest_unsynced_age_seconds" in metrics
    assert _get(app.health.port, "/nope")[0] == 404


def test_ready_fails_when_disk_is_low(start_app: Callable[..., ConnectorApp]) -> None:
    app = start_app(connector_min_free_disk_bytes=10**18)
    assert app.health is not None
    status, body = _get(app.health.port, "/health/ready")
    assert status == 503 and body["checks"]["disk"] == "below_threshold"  # type: ignore[index]


# ------------------------------------------------------------ config


def test_production_requires_https_and_an_ae_policy(tmp_path: Path) -> None:
    base = {"OCULAR_ENV": "production", "connector_data_dir": tmp_path, "log_format": "json"}
    with pytest.raises(ValueError, match="HTTPS"):
        ConnectorSettings(**base, connector_gateway_url="http://gw",
                          connector_allowed_calling_aets=["X"])  # fmt: skip
    with pytest.raises(ValueError, match="CALLING_AETS"):
        ConnectorSettings(**base, connector_gateway_url="https://gw")
    ok = ConnectorSettings(**base, connector_gateway_url="https://gw",
                           connector_allowed_calling_aets=["OCT_1", "FUNDUS_2"])  # fmt: skip
    assert ok.connector_allowed_calling_aets == ["OCT_1", "FUNDUS_2"]
    assert not hasattr(ok, "connector_tls_verify")  # there is no way to disable TLS checks
    with pytest.raises(ValueError, match="AE titles"):
        ConnectorSettings(**base, connector_gateway_url="https://gw",
                          connector_allowed_calling_aets=["WAY_TOO_LONG_AE_TITLE_X"])  # fmt: skip


# ------------------------------------------------------------ logs


def test_logs_never_contain_token_or_phi(
    start_app: Callable[..., ConnectorApp], gateway: FakeGateway, dcm: Path, tmp_path: Path
) -> None:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    previous = root.level
    root.setLevel(logging.DEBUG)
    try:
        app = start_app()
        _store(app, dcm)  # offline first
        wait_for(lambda: app.db.all_items()[0].attempt_count >= 1)
        gateway.online = True
        wait_for(lambda: states(app) == [State.SYNCED])
        bad = send_dicom([dcm], host="127.0.0.1", port=app.listener.port,
                         called_aet="OCULAR_CONNECTOR", calling_aet="INTRUDER")  # fmt: skip
        assert not bad.associated
    finally:
        root.removeHandler(handler)
        root.setLevel(previous)
    text = stream.getvalue()
    assert "dicom.store.stored" in text and "sync.item.synced" in text
    assert TOKEN not in text and "Bearer" not in text
    for phi in SYNTHETIC_PHI:
        assert phi not in text, phi
    for line in text.splitlines():
        json.loads(line)  # structured
