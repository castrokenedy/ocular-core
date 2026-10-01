"""OCULAR Gateway v0.1 — application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.errors import register_exception_handlers
from app.api.middleware import RequestContextMiddleware
from app.api.routes import admin, connectors, dicom_upload, health, imaging, ingestion, viewer
from app.core.admin_auth import build_admin_verifier
from app.core.config import Settings, get_settings
from app.core.database import create_engine, create_sessionmaker
from app.core.logging import configure_logging, get_logger
from app.core.telemetry import setup_telemetry

logger = get_logger(__name__)

CORS_ALLOW_HEADERS = [
    "authorization",
    "content-type",
    "idempotency-key",
    "x-correlation-id",
    "x-request-id",
    "x-organization-id",
    # Sent by the admin simulator (src/lib/gateway.ts) — harmless, kept for compatibility.
    "apikey",
    "x-client-info",
]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(
        service=settings.service_name,
        environment=settings.environment.value,
        level=settings.log_level,
        fmt=settings.log_format,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # The engine connects lazily: the process starts (and /health/live answers)
        # even if PostgreSQL is down; /health/ready reports it.
        engine = create_engine(settings)
        app.state.engine = engine
        app.state.sessionmaker = create_sessionmaker(engine)
        logger.info("gateway.startup", extra={"event": "gateway.startup", "version": __version__})
        try:
            yield
        finally:
            # Reached on SIGTERM after uvicorn drained in-flight requests.
            await engine.dispose()
            logger.info("gateway.shutdown", extra={"event": "gateway.shutdown"})

    app = FastAPI(
        title="OCULAR Gateway",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if settings.expose_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.expose_docs else None,
    )
    app.state.settings = settings
    app.state.admin_verifier = build_admin_verifier(settings)

    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(connectors.router)
    app.include_router(ingestion.router)
    app.include_router(dicom_upload.router)
    app.include_router(admin.router)
    app.include_router(imaging.router)
    app.include_router(viewer.router)

    # Middleware order: the last added is the outermost.
    if settings.cors_allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allow_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=CORS_ALLOW_HEADERS,
            expose_headers=["X-Request-ID", "X-Correlation-ID"],
            max_age=600,
        )
    app.add_middleware(
        RequestContextMiddleware,
        max_body_bytes=settings.max_json_body_bytes,
        body_limits=((dicom_upload.UPLOAD_PATH, settings.max_dicom_upload_bytes),),
    )

    setup_telemetry(app, settings)
    return app
