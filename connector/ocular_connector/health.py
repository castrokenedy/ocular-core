"""Local health endpoints (stdlib HTTP server — bind to localhost/LAN only).

GET /health/live   the process is up
GET /health/ready  can this connector ACCEPT exams right now?
                     sqlite reachable · spool writable · free disk ≥ threshold · DIMSE listening
                   The cloud is reported separately ("cloud": connected/degraded/unknown)
                   and NEVER makes the connector unready: exams are received offline.

The body carries spool metrics (bytes, item count, oldest unsynced age, free
disk). No PHI, no token.
"""

from __future__ import annotations

import json
import shutil
import threading
import uuid
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from ocular_connector import __version__
from ocular_connector.config import ConnectorSettings
from ocular_connector.logs import get_logger
from ocular_connector.spooldb import SpoolDatabase

logger = get_logger(__name__)


def readiness(
    settings: ConnectorSettings,
    db: SpoolDatabase,
    *,
    listener_running: Callable[[], bool],
    cloud: Callable[[], dict[str, Any]],
    free_disk: Callable[[], int] | None = None,
) -> tuple[bool, dict[str, Any]]:
    checks: dict[str, str] = {}
    metrics: dict[str, Any] = {}
    try:
        with db.connection() as conn:
            conn.execute("SELECT 1").fetchone()
        metrics.update(db.metrics())
        checks["sqlite"] = "ok"
    except Exception as exc:
        checks["sqlite"] = f"error:{type(exc).__name__}"
    probe = settings.spool_dir / f".ready-{uuid.uuid4().hex}"
    try:
        settings.spool_dir.mkdir(parents=True, exist_ok=True)
        probe.write_bytes(b"ok")
        probe.unlink()
        checks["spool_writable"] = "ok"
    except OSError as exc:
        checks["spool_writable"] = f"error:{type(exc).__name__}"
    free = (free_disk or (lambda: shutil.disk_usage(settings.connector_data_dir).free))()
    metrics["free_disk_bytes"] = free
    metrics["min_free_disk_bytes"] = settings.connector_min_free_disk_bytes
    checks["disk"] = "ok" if free >= settings.connector_min_free_disk_bytes else "below_threshold"
    checks["dimse_listener"] = "ok" if listener_running() else "stopped"
    ready = all(v == "ok" for v in checks.values())
    return ready, {
        "status": "ready" if ready else "not_ready",
        "checks": checks,
        "cloud": cloud(),
        "metrics": metrics,
        "version": __version__,
    }


class HealthServer:
    def __init__(
        self,
        settings: ConnectorSettings,
        ready_fn: Callable[[], tuple[bool, dict[str, Any]]],
    ) -> None:
        self.settings = settings
        ready = ready_fn

        class Handler(BaseHTTPRequestHandler):
            def _send(self, status: int, body: dict[str, Any]) -> None:
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                if self.path == "/health/live":
                    self._send(200, {"status": "live", "version": __version__})
                elif self.path == "/health/ready":
                    ok, body = ready()
                    self._send(200 if ok else 503, body)
                else:
                    self._send(404, {"error": "not_found"})

            def log_message(self, format: str, *args: Any) -> None:
                return  # access logs are noise here; no PHI flows through this server

        self._server = ThreadingHTTPServer(
            (settings.connector_health_host, settings.connector_health_port), Handler
        )
        self._server.daemon_threads = True
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._server.serve_forever, name="ocular-health", daemon=True
        )
        self._thread.start()
        logger.info("health.started", extra={"event": "health.started", "port": self.port})

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
