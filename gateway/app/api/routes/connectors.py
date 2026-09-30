from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends

from app.api.dependencies import AppSettings, DbSession, Events, require_scope
from app.domain.connectors.scopes import Scope
from app.domain.connectors.status import ConnectorContext
from app.schemas.common import ErrorEnvelope
from app.schemas.connectors import (
    ConnectorIdentityResponse,
    HeartbeatRequest,
    HeartbeatResponse,
)
from app.services.connectors import record_heartbeat

AUTH_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorEnvelope},
    403: {"model": ErrorEnvelope},
    503: {"model": ErrorEnvelope},
}

router = APIRouter(prefix="/api/v1/connectors", tags=["connectors"], responses=AUTH_ERRORS)


@router.get("/me", response_model=ConnectorIdentityResponse)
async def me(
    ctx: Annotated[ConnectorContext, Depends(require_scope(Scope.CONNECTOR_IDENTIFY))],
) -> ConnectorIdentityResponse:
    return ConnectorIdentityResponse(
        connectorId=ctx.connector_id,
        organizationId=ctx.organization_id,
        connectorName=ctx.connector_name,
        scope=ctx.scope,
        scopes=sorted(s.value for s in ctx.scopes),
    )


@router.post("/heartbeat", response_model=HeartbeatResponse)
async def heartbeat(
    ctx: Annotated[ConnectorContext, Depends(require_scope(Scope.CONNECTOR_HEARTBEAT))],
    session: DbSession,
    events: Events,
    settings: AppSettings,
    payload: Annotated[HeartbeatRequest | None, Body()] = None,
) -> HeartbeatResponse:
    return await record_heartbeat(session, events, ctx, payload or HeartbeatRequest(), settings)
