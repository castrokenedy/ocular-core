"""Imaging worker process: `python -m app.worker [run|healthcheck]`.

run          consume imaging processing jobs until SIGTERM/SIGINT
healthcheck  exit 0 if THIS container's worker heartbeat is recent (Docker HEALTHCHECK;
             matched by hostname, no HTTP server involved)
"""

from __future__ import annotations

import argparse
import asyncio
import signal
import socket
import sys

from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.core.database import create_engine, create_sessionmaker
from app.core.logging import configure_logging
from app.imaging.pipeline import ImagingPipeline, RenderSettings
from app.services.imaging_processing import ImagingProcessingService
from app.storage.factory import build_storage_provider
from app.workers.imaging_worker import ImagingWorker, WorkerConfig
from app.workers.queue import PostgresJobQueue


def render_settings(settings: Settings) -> RenderSettings:
    return RenderSettings(
        thumbnail_max_dimension=settings.imaging_thumbnail_max_dimension,
        preview_max_dimension=settings.imaging_preview_max_dimension,
        thumbnail_quality=settings.imaging_thumbnail_quality,
        preview_quality=settings.imaging_preview_quality,
    )


def worker_config(settings: Settings) -> WorkerConfig:
    return WorkerConfig(
        poll_seconds=settings.imaging_worker_poll_seconds,
        lease_seconds=settings.imaging_worker_lease_seconds,
        heartbeat_seconds=settings.imaging_worker_heartbeat_seconds,
        retry_base_seconds=settings.imaging_worker_retry_base_seconds,
        retry_max_seconds=settings.imaging_worker_retry_max_seconds,
    )


async def run(settings: Settings) -> None:
    engine = create_engine(settings)
    sessions = create_sessionmaker(engine)
    service = ImagingProcessingService(
        sessions, build_storage_provider(settings), ImagingPipeline(render_settings(settings))
    )
    worker = ImagingWorker(sessions, PostgresJobQueue(sessions), service, worker_config(settings))
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, worker.stop)
        except NotImplementedError:  # pragma: no cover - Windows dev runs
            signal.signal(sig, lambda *_: worker.stop())
    try:
        await worker.run()
    finally:
        await engine.dispose()


async def healthcheck(settings: Settings) -> int:
    engine = create_engine(settings)
    try:
        async with engine.connect() as conn:
            age = (
                await conn.execute(
                    text(
                        "SELECT extract(epoch FROM now() - max(last_heartbeat_at)) "
                        "FROM imaging_workers WHERE hostname = :host AND status = 'running'"
                    ),
                    {"host": socket.gethostname()},
                )
            ).scalar()
    finally:
        await engine.dispose()
    limit = settings.imaging_worker_heartbeat_seconds * 3 + 5
    return 0 if age is not None and float(age) <= limit else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.worker")
    parser.add_argument("command", nargs="?", default="run", choices=["run", "healthcheck"])
    args = parser.parse_args(argv)
    settings = get_settings()
    if args.command == "healthcheck":
        return asyncio.run(healthcheck(settings))
    configure_logging(
        service=f"{settings.service_name}-imaging-worker",
        environment=settings.environment.value,
        level=settings.log_level,
        fmt=settings.log_format,
    )
    asyncio.run(run(settings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
