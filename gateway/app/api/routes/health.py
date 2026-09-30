from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.database import ping
from app.core.logging import get_logger
from app.schemas.common import HealthLiveResponse, HealthReadyResponse

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


@router.get("/health/live", response_model=HealthLiveResponse)
async def live() -> HealthLiveResponse:
    """Process is alive. Never touches dependencies (a DB outage must not kill tasks)."""
    return HealthLiveResponse()


@router.get(
    "/health/ready",
    response_model=HealthReadyResponse,
    responses={503: {"model": HealthReadyResponse}},
)
async def ready(request: Request) -> JSONResponse:
    """Ready to receive traffic: PostgreSQL reachable. No DSN/driver detail is exposed."""
    settings = request.app.state.settings
    database_ok = await ping(request.app.state.engine, settings.db_readiness_timeout_seconds)
    if not database_ok:
        logger.warning("health.not_ready", extra={"event": "health.not_ready", "check": "database"})
        body = HealthReadyResponse(status="not_ready", checks={"database": "unavailable"})
        return JSONResponse(status_code=503, content=body.model_dump())
    body = HealthReadyResponse(status="ready", checks={"database": "ok"})
    return JSONResponse(status_code=200, content=body.model_dump())
