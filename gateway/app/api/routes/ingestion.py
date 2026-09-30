from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header
from fastapi.responses import JSONResponse

from app.api.dependencies import AppSettings, DbSession, Events, require_scope
from app.domain.connectors.scopes import Scope
from app.domain.connectors.status import ConnectorContext
from app.schemas.common import ErrorEnvelope
from app.schemas.ingestion import (
    CompleteIngestionSessionResponse,
    CreateIngestionSessionRequest,
    CreateIngestionSessionResponse,
    GetIngestionSessionResponse,
    IngestionSessionOut,
)
from app.services import ingestion as service

ERRORS: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorEnvelope} for code in (400, 401, 403, 404, 409, 413, 503)
}

router = APIRouter(prefix="/api/v1/ingestion", tags=["ingestion"], responses=ERRORS)


@router.post(
    "/sessions",
    status_code=201,
    response_model=CreateIngestionSessionResponse,
    responses={200: {"model": CreateIngestionSessionResponse, "description": "Idempotent replay"}},
)
async def create_session(
    ctx: Annotated[ConnectorContext, Depends(require_scope(Scope.INGESTION_CREATE))],
    session: DbSession,
    events: Events,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    payload: Annotated[CreateIngestionSessionRequest | None, Body()] = None,
) -> JSONResponse:
    """201 when created, 200 when an idempotent replay returns the existing session."""
    result = await service.create_session(
        session, events, ctx, idempotency_key, payload or CreateIngestionSessionRequest()
    )
    body = CreateIngestionSessionResponse(
        session=IngestionSessionOut.model_validate(result.session),
        duplicated=result.duplicated,
    )
    return JSONResponse(
        status_code=200 if result.duplicated else 201, content=body.model_dump(mode="json")
    )


@router.get("/sessions/{session_id}", response_model=GetIngestionSessionResponse)
async def get_session(
    session_id: str,
    ctx: Annotated[ConnectorContext, Depends(require_scope(Scope.INGESTION_READ))],
    session: DbSession,
) -> GetIngestionSessionResponse:
    found = await service.get_session(session, ctx, session_id)
    return GetIngestionSessionResponse(session=IngestionSessionOut.model_validate(found))


@router.post(
    "/sessions/{session_id}/complete",
    status_code=202,
    response_model=CompleteIngestionSessionResponse,
)
async def complete_session(
    session_id: str,
    ctx: Annotated[ConnectorContext, Depends(require_scope(Scope.INGESTION_COMPLETE))],
    session: DbSession,
    events: Events,
    settings: AppSettings,
) -> CompleteIngestionSessionResponse:
    result = await service.complete_session(session, events, ctx, session_id, settings)
    return CompleteIngestionSessionResponse(
        accepted=True,
        sessionId=str(result.session.id),
        status=result.session.status,
        processingJobId=str(result.job.id),
        duplicated=result.replayed,
    )
