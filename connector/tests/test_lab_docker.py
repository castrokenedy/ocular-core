"""Local Lab end-to-end with real containers (opt-in: OCULAR_LAB_E2E=1).

Runs an isolated compose project (own name, own host ports, own volumes) so it
never touches a developer's running lab:

  gateway STOPPED → C-STORE from the host → Success → spool + SQLite in the
  connector volume → `restart` AND `--force-recreate` of the connector container
  → item still there, unsynced → gateway started → automatic sync → PostgreSQL
  rows + MinIO object with the same SHA-256 → resend → zero duplication.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pydicom
import pytest

from ocular_connector.devtools import generate_test_dicom, send_dicom

pytestmark = pytest.mark.lab

COMPOSE_DIR = Path(__file__).resolve().parents[2] / "gateway"
PROJECT = "ocular-lab-04d-test"
PORTS = {
    "POSTGRES_HOST_PORT": "55462",
    "MINIO_API_HOST_PORT": "59030",
    "MINIO_CONSOLE_HOST_PORT": "59031",
    "GATEWAY_HOST_PORT": "8030",
    "CONNECTOR_DICOM_HOST_PORT": "11132",
    "CONNECTOR_HEALTH_HOST_PORT": "8091",
}
ENV = {**os.environ, **PORTS, "MSYS_NO_PATHCONV": "1"}


def compose(*args: str, check: bool = True, timeout: int = 900) -> str:
    # Docker writes UTF-8 on every platform; without an explicit encoding Windows decodes with
    # the ANSI code page (cp1252) and the reader thread dies on bytes such as 0x81, dropping
    # the output. Undecodable bytes become U+FFFD; the exit code and JSON parsing stay strict.
    result = subprocess.run(
        ["docker", "compose", "-p", PROJECT, *args],
        cwd=COMPOSE_DIR, env=ENV, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )  # fmt: skip
    if check and result.returncode != 0:
        raise AssertionError(f"docker compose {' '.join(args)} failed:\n{result.stderr[-2000:]}")
    return result.stdout


def wait_for(predicate: Callable[[], bool], timeout: float = 120) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except Exception:  # noqa: S110 - container still starting
            pass
        time.sleep(1)
    raise AssertionError("condition not reached in time")


def ready() -> bool:
    url = f"http://127.0.0.1:{PORTS['CONNECTOR_HEALTH_HOST_PORT']}/health/ready"
    with urllib.request.urlopen(url, timeout=3) as r:
        return bool(r.status == 200)


def status() -> dict[str, Any]:
    return dict(json.loads(compose("exec", "-T", "connector", "python", "-m",
                                   "ocular_connector", "status")))  # fmt: skip


def psql(sql: str) -> str:
    return compose("exec", "-T", "postgres", "psql", "-U", "ocular", "-d", "ocular", "-At", "-c",
                   sql).strip()  # fmt: skip


@pytest.fixture(scope="module")
def lab() -> Iterator[None]:
    if os.environ.get("OCULAR_LAB_E2E") != "1":
        pytest.skip("set OCULAR_LAB_E2E=1 to run the docker Local Lab test")
    compose("down", "-v", check=False)
    try:
        yield
    finally:
        compose("down", "-v", check=False)


def test_lab_offline_restart_online_sync(lab: None, tmp_path: Path) -> None:
    # 1. everything except the gateway ("cloud offline")
    compose("up", "-d", "--build", "postgres", "minio", "minio-init", "migrate",
            "connector-credentials", "connector")  # fmt: skip
    assert "gateway" not in compose("ps", "--services", "--status", "running")
    wait_for(ready)

    sample = generate_test_dicom(tmp_path / "lab.dcm", frames=2)
    sop = str(pydicom.dcmread(sample, stop_before_pixels=True).SOPInstanceUID)
    port = int(PORTS["CONNECTOR_DICOM_HOST_PORT"])
    # 2-3. C-ECHO + C-STORE Success with no cloud
    sent = send_dicom([sample], host="127.0.0.1", port=port, called_aet="OCULAR_CONNECTOR")
    assert sent.echo_status == 0 and sent.store_statuses == [0]
    before = status()
    assert before["spool_item_count"] == 1 and "SYNCED" not in before["items_by_state"]

    # 4. container restart AND recreation: the spool lives in the named volume
    compose("restart", "connector")
    wait_for(ready)
    compose("up", "-d", "--force-recreate", "--no-deps", "connector")
    wait_for(ready)
    after = status()
    assert after["spool_item_count"] == 1 and "SYNCED" not in after["items_by_state"]
    assert after["unsynced_bytes"] == before["unsynced_bytes"] > 0

    # 5. cloud back → automatic sync
    compose("up", "-d", "gateway")
    wait_for(lambda: status()["items_by_state"].get("SYNCED") == 1, 180)

    # 6. PostgreSQL + MinIO
    assert psql("select count(*) from imaging_studies") == "1"
    assert psql("select count(*) from imaging_series") == "1"
    row = psql(f"select sha256 || ' ' || storage_path from imaging_instances "
               f"where sop_instance_uid = '{sop}' and storage_status = 'stored'")  # fmt: skip
    sha, key = row.split()
    minio_sha = compose(
        "exec", "-T", "minio", "sh", "-c",
        "mc alias set lab http://127.0.0.1:9000 \"$MINIO_ROOT_USER\" \"$MINIO_ROOT_PASSWORD\" "
        f">/dev/null && mc cat lab/ocular-dicom-originals-dev/{key} | sha256sum",
    ).split()[0]  # fmt: skip
    assert minio_sha == sha

    # 7. resend → no duplicate anywhere
    again = send_dicom([sample], host="127.0.0.1", port=port, called_aet="OCULAR_CONNECTOR")
    assert again.store_statuses == [0]
    time.sleep(3)
    assert status()["spool_item_count"] == 1
    assert psql("select count(*) from imaging_instances") == "1"
    assert psql("select count(*) from processing_jobs") == "1"

    # 8. no token / PHI in any container log
    logs = compose("logs", "connector", "gateway")
    assert "oc_live_" not in logs and "Bearer" not in logs
    assert "OCULAR^SYNTHETIC" not in logs and "SYNTHETIC-0001" not in logs
