"""Connector process wiring.

Start order matters: directories → SQLite (WAL) → crash RECOVERY → DIMSE
listener → sync worker → health. Recovery completes before the first
association is accepted, so an exam is never received on top of an
unreconciled state. Stop order is the reverse; in-flight C-STOREs finish
(pynetdicom shutdown waits for association threads) and anything not yet
durable was never acknowledged.
"""

from __future__ import annotations

import os
import signal
import threading
from types import FrameType
from typing import Any

import httpx

from ocular_connector.config import ConnectorSettings
from ocular_connector.gateway_client import GatewayClient
from ocular_connector.health import HealthServer, readiness
from ocular_connector.logs import get_logger, set_identity
from ocular_connector.receiver import StoreService
from ocular_connector.recovery import RecoveryReport, recover
from ocular_connector.scp import DicomListener
from ocular_connector.spooldb import SpoolDatabase
from ocular_connector.sync import SyncWorker

logger = get_logger(__name__)


class ConnectorApp:
    def __init__(
        self,
        settings: ConnectorSettings,
        *,
        transport: httpx.BaseTransport | None = None,
        start_health: bool = True,
    ) -> None:
        self.settings = settings
        self.db = SpoolDatabase(settings.database_path)
        self.sync = SyncWorker(settings, self.db, GatewayClient(settings, transport))
        self.store = StoreService(settings, self.db, on_stored=self.sync.wake)
        self.listener = DicomListener(settings, self.store)
        self.health: HealthServer | None = None
        self._start_health = start_health
        self.recovery: RecoveryReport | None = None

    def ready(self) -> tuple[bool, dict[str, Any]]:
        return readiness(
            self.settings,
            self.db,
            listener_running=lambda: self.listener.running,
            cloud=self.sync.cloud.snapshot,
        )

    def start(self) -> None:
        for directory in (self.settings.spool_dir, self.settings.quarantine_dir,
                          self.settings.state_dir):  # fmt: skip
            directory.mkdir(parents=True, exist_ok=True)
            if os.name == "posix":
                directory.chmod(0o700)
        self.db.initialize()
        set_identity(
            connector_id=self.db.get_meta("connector_id"),
            organization_id=self.db.get_meta("organization_id"),
        )
        self.recovery = recover(self.settings, self.db)
        self.listener.start()
        self.sync.start()
        if self._start_health:
            self.health = HealthServer(self.settings, self.ready)
            self.health.start()
        logger.info("connector.started", extra={"event": "connector.started"})

    def stop(self) -> None:
        if self.health is not None:
            self.health.stop()
        self.listener.stop()
        self.sync.stop()
        logger.info("connector.stopped", extra={"event": "connector.stopped"})

    def run_forever(self) -> None:
        stop = threading.Event()

        def _signal(signum: int, _frame: FrameType | None) -> None:
            logger.info("connector.signal", extra={"event": "connector.signal", "signal": signum})
            stop.set()

        signal.signal(signal.SIGTERM, _signal)
        signal.signal(signal.SIGINT, _signal)
        self.start()
        try:
            stop.wait()
        finally:
            self.stop()
