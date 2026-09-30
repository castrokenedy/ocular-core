from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.context import connector_id_var, organization_id_var
from app.domain.connectors.scopes import Scope
from app.domain.connectors.status import ConnectorContext
from app.events.database import DatabaseEventPublisher
from app.events.publisher import EventPublisher
from app.services.auth import authenticate_connector, ensure_scope


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One AsyncSession per request. Uncommitted work (e.g. after an error) is
    rolled back when the session closes, releasing any row locks."""
    factory: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with factory() as session:
        try:
            yield session
        except BaseException:
            await session.rollback()
            raise


DbSession = Annotated[AsyncSession, Depends(get_db_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_event_publisher(session: DbSession) -> EventPublisher:
    return DatabaseEventPublisher(session)


async def get_connector_context(
    session: DbSession,
    settings: AppSettings,
    authorization: Annotated[str | None, Header(include_in_schema=False)] = None,
) -> ConnectorContext:
    ctx = await authenticate_connector(
        session,
        authorization,
        settings.connector_token_prefixes,
        legacy_ingest_scope_enabled=settings.legacy_ingest_scope_enabled,
    )
    # Enrich logs for the rest of the request (reset by RequestContextMiddleware).
    connector_id_var.set(ctx.connector_id)
    organization_id_var.set(ctx.organization_id)
    return ctx


def require_scope(scope: Scope) -> Callable[[ConnectorContext], ConnectorContext]:
    """Route dependency: authenticated connector that holds `scope` (else 403)."""

    def dependency(
        ctx: Annotated[ConnectorContext, Depends(get_connector_context)],
    ) -> ConnectorContext:
        ensure_scope(ctx, scope)
        return ctx

    return dependency


Events = Annotated[EventPublisher, Depends(get_event_publisher)]
