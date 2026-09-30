"""Admin API (user JWT) — REST replacement for the TS `gateway-admin` `op` endpoint.

GET  /api/v1/admin/connectors                         list
POST /api/v1/admin/connectors                         register (+ first credential, token once)
POST /api/v1/admin/connectors/{id}/disable            disable (reversible)
POST /api/v1/admin/connectors/{id}/enable             enable
POST /api/v1/admin/connectors/{id}/revoke             revoke connector + all credentials (final)
GET  /api/v1/admin/connectors/{id}/credentials        list credentials (no secrets)
POST /api/v1/admin/connectors/{id}/credentials        issue credential (token once)
POST /api/v1/admin/credentials/{id}/revoke            revoke one credential
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header, Request
from fastapi.responses import JSONResponse

from app.api.dependencies import AppSettings, DbSession, Events
from app.core.admin_auth import AdminTokenVerifier
from app.core.config import Settings
from app.core.context import organization_id_var
from app.core.security import extract_bearer_token
from app.domain.connectors.scopes import Scope, validate_requested_scopes
from app.domain.connectors.status import effective_status
from app.domain.errors import InvalidRequest, Unauthenticated
from app.models import Connector
from app.schemas.admin import (
    ConnectorListResponse,
    ConnectorOut,
    ConnectorResponse,
    CredentialListResponse,
    CredentialOut,
    IssueCredentialRequest,
    IssueCredentialResponse,
    RegisterConnectorRequest,
    RegisterConnectorResponse,
    RevokeConnectorResponse,
    RevokeCredentialResponse,
)
from app.schemas.common import ErrorEnvelope
from app.services.admin import AdminContext, AdminService, resolve_admin_context

ERRORS: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorEnvelope} for code in (400, 401, 403, 404, 409, 413, 503)
}
router = APIRouter(prefix="/api/v1/admin", tags=["admin"], responses=ERRORS)


async def get_admin_context(
    request: Request,
    session: DbSession,
    settings: AppSettings,
    authorization: Annotated[str | None, Header(include_in_schema=False)] = None,
    organization_header: Annotated[str | None, Header(alias="X-Organization-ID")] = None,
) -> AdminContext:
    token = extract_bearer_token(authorization)
    if token is None:
        raise Unauthenticated()
    verifier: AdminTokenVerifier = request.app.state.admin_verifier
    identity = await verifier.verify(token)
    ctx = await resolve_admin_context(
        session, identity.user_id, organization_header, settings.admin_allowed_roles
    )
    organization_id_var.set(ctx.organization_id)
    return ctx


Admin = Annotated[AdminContext, Depends(get_admin_context)]


def _service(session: DbSession, events: Events, ctx: Admin) -> AdminService:
    return AdminService(session, events, ctx)


Service = Annotated[AdminService, Depends(_service)]


def _scopes(raw: list[str] | None) -> frozenset[Scope] | None:
    if raw is None:
        return None
    try:
        return validate_requested_scopes(raw)
    except ValueError as exc:
        raise InvalidRequest(str(exc)) from None


def _connector_out(connector: Connector, settings: Settings) -> ConnectorOut:
    out = ConnectorOut.model_validate(connector)
    out.effective_status = effective_status(
        stored_status=connector.status,
        last_seen_at=connector.last_seen_at,
        now=datetime.now(UTC),
        online_window_seconds=settings.connector_online_window_seconds,
        offline_after_seconds=settings.connector_offline_after_seconds,
    ).value
    return out


@router.get("/connectors", response_model=ConnectorListResponse)
async def list_connectors(service: Service, settings: AppSettings) -> ConnectorListResponse:
    connectors = await service.list_connectors()
    return ConnectorListResponse(connectors=[_connector_out(c, settings) for c in connectors])


@router.post("/connectors", status_code=201, response_model=RegisterConnectorResponse)
async def register_connector(
    service: Service, settings: AppSettings, payload: Annotated[RegisterConnectorRequest, Body()]
) -> JSONResponse:
    connector, issued = await service.register_connector(
        name=payload.name,
        site_id=payload.siteId,
        unit_name=payload.unitName,
        version=payload.version,
        scopes=_scopes(payload.scopes),
        expires_at=payload.expiresAt,
    )
    body = RegisterConnectorResponse(
        connector=_connector_out(connector, settings),
        credential=CredentialOut.build(
            issued.credential, legacy_ingest_enabled=settings.legacy_ingest_scope_enabled
        ),
        token=issued.token.plaintext,
    )
    return JSONResponse(status_code=201, content=body.model_dump(mode="json"))


@router.post("/connectors/{connector_id}/disable", response_model=ConnectorResponse)
async def disable_connector(
    connector_id: str, service: Service, settings: AppSettings
) -> ConnectorResponse:
    connector = await service.set_enabled(connector_id, enabled=False)
    return ConnectorResponse(connector=_connector_out(connector, settings))


@router.post("/connectors/{connector_id}/enable", response_model=ConnectorResponse)
async def enable_connector(
    connector_id: str, service: Service, settings: AppSettings
) -> ConnectorResponse:
    connector = await service.set_enabled(connector_id, enabled=True)
    return ConnectorResponse(connector=_connector_out(connector, settings))


@router.post("/connectors/{connector_id}/revoke", response_model=RevokeConnectorResponse)
async def revoke_connector(connector_id: str, service: Service) -> RevokeConnectorResponse:
    connector, revoked = await service.revoke_connector(connector_id)
    return RevokeConnectorResponse(
        revoked=True, connectorId=str(connector.id), credentialsRevoked=revoked
    )


@router.get("/connectors/{connector_id}/credentials", response_model=CredentialListResponse)
async def list_credentials(
    connector_id: str, service: Service, settings: AppSettings
) -> CredentialListResponse:
    credentials = await service.list_credentials(connector_id)
    return CredentialListResponse(
        credentials=[
            CredentialOut.build(c, legacy_ingest_enabled=settings.legacy_ingest_scope_enabled)
            for c in credentials
        ]
    )


@router.post(
    "/connectors/{connector_id}/credentials",
    status_code=201,
    response_model=IssueCredentialResponse,
)
async def issue_credential(
    connector_id: str,
    service: Service,
    settings: AppSettings,
    payload: Annotated[IssueCredentialRequest | None, Body()] = None,
) -> JSONResponse:
    request = payload or IssueCredentialRequest()
    issued = await service.issue_credential(
        connector_id, scopes=_scopes(request.scopes), expires_at=request.expiresAt
    )
    body = IssueCredentialResponse(
        credential=CredentialOut.build(
            issued.credential, legacy_ingest_enabled=settings.legacy_ingest_scope_enabled
        ),
        token=issued.token.plaintext,
    )
    return JSONResponse(status_code=201, content=body.model_dump(mode="json"))


@router.post("/credentials/{credential_id}/revoke", response_model=RevokeCredentialResponse)
async def revoke_credential(credential_id: str, service: Service) -> RevokeCredentialResponse:
    credential = await service.revoke_credential(credential_id)
    return RevokeCredentialResponse(revoked=True, credentialId=str(credential.id))
