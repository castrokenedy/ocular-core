"""Admin API use cases (replacement for the TS `gateway-admin` function).

Organization context is resolved server-side from `org_members`:
  * the user must be a member (no fallback organization — the TS adapter fell
    back to a default org for users without membership);
  * with several memberships, `X-Organization-ID` selects one, and it must be
    one of the user's memberships;
  * the membership role must be in ADMIN_ALLOWED_ROLES.
Resources of other organizations answer 404 NOT_FOUND.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import current_correlation_id, current_request_id
from app.core.db_context import bind_db_context
from app.core.logging import get_logger
from app.core.security import IssuedToken, generate_connector_token
from app.domain.connectors.scopes import DEFAULT_CONNECTOR_SCOPES, Scope, format_scopes
from app.domain.connectors.status import ConnectorStatus, CredentialStatus
from app.domain.errors import Forbidden, InvalidRequest, NotFound
from app.events.publisher import DomainEvent, EventPublisher
from app.models import Connector, ConnectorCredential, OrgMember
from app.repositories.audit import AuditLogRepository
from app.repositories.connectors import ConnectorRepository

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class AdminContext:
    user_id: str
    organization_id: str
    role: str | None

    @property
    def org_uuid(self) -> uuid.UUID:
        return uuid.UUID(self.organization_id)


@dataclass(frozen=True, slots=True)
class IssuedCredential:
    credential: ConnectorCredential
    token: IssuedToken


async def resolve_admin_context(
    session: AsyncSession,
    user_id: str,
    requested_organization_id: str | None,
    allowed_roles: list[str],
) -> AdminContext:
    await bind_db_context(session, user_id=user_id)
    rows = (
        await session.execute(
            select(OrgMember.organization_id, OrgMember.role).where(
                OrgMember.user_id == uuid.UUID(user_id)
            )
        )
    ).all()
    memberships = {str(org): role for org, role in rows}
    if not memberships:
        raise Forbidden("User is not a member of any organization.")

    if requested_organization_id:
        organization_id = requested_organization_id.strip().lower()
        if organization_id not in memberships:
            raise Forbidden()
    elif len(memberships) == 1:
        organization_id = next(iter(memberships))
    else:
        raise InvalidRequest("X-Organization-ID is required for users with several organizations.")

    role = memberships[organization_id]
    if role not in allowed_roles:
        raise Forbidden("Membership role is not allowed to administer connectors.")

    await bind_db_context(session, organization_id=organization_id)
    await session.commit()
    return AdminContext(user_id=user_id, organization_id=organization_id, role=role)


def _parse_id(raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise NotFound() from None


class AdminService:
    def __init__(self, session: AsyncSession, events: EventPublisher, ctx: AdminContext) -> None:
        self._session = session
        self._events = events
        self._ctx = ctx
        self._repo = ConnectorRepository(session)
        self._audit = AuditLogRepository(session)

    # ------------------------------------------------------------ helpers

    async def _record(
        self, action: str, entity_type: str, entity_id: uuid.UUID, **metadata: object
    ) -> None:
        """Every admin mutation is both a domain event and an audit entry."""
        await self._events.publish(
            DomainEvent(
                event_type=action,
                organization_id=self._ctx.organization_id,
                aggregate_type=entity_type,
                aggregate_id=str(entity_id),
                correlation_id=current_correlation_id(),
                causation_id=current_request_id(),
                payload={k: v for k, v in metadata.items()},
            )
        )
        self._audit.record(
            organization_id=self._ctx.org_uuid,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata={**metadata, "correlation_id": current_correlation_id()},
            user_id=uuid.UUID(self._ctx.user_id),
        )

    async def _connector(self, raw_id: str, *, for_update: bool = False) -> Connector:
        connector = await self._repo.find_connector(
            self._ctx.org_uuid, _parse_id(raw_id), for_update=for_update
        )
        if connector is None:
            raise NotFound("Connector not found.")
        return connector

    async def _new_credential(
        self,
        connector: Connector,
        scopes: frozenset[Scope],
        expires_at: datetime | None,
    ) -> IssuedCredential:
        if expires_at is not None and expires_at <= datetime.now(UTC):
            raise InvalidRequest("expiresAt must be in the future.")
        token = generate_connector_token()
        credential = await self._repo.add_credential(
            ConnectorCredential(
                organization_id=self._ctx.org_uuid,
                connector_id=connector.id,
                token_prefix=token.token_prefix,
                token_hash=token.token_hash,
                scope=format_scopes(scopes),
                status=CredentialStatus.ACTIVE.value,
                expires_at=expires_at,
                metadata_={"issued_by": self._ctx.user_id},
            )
        )
        await self._record(
            "connector.credential.issued",
            "connector_credential",
            credential.id,
            connector_id=str(connector.id),
            token_prefix=credential.token_prefix,
            scopes=credential.scope,
            expires_at=expires_at.isoformat() if expires_at else None,
        )
        return IssuedCredential(credential=credential, token=token)

    # ------------------------------------------------------------ connectors

    async def list_connectors(self) -> list[Connector]:
        return await self._repo.list_connectors(self._ctx.org_uuid)

    async def register_connector(
        self,
        *,
        name: str,
        site_id: str | None,
        unit_name: str | None,
        version: str | None,
        scopes: frozenset[Scope] | None,
        expires_at: datetime | None,
    ) -> tuple[Connector, IssuedCredential]:
        connector = await self._repo.add_connector(
            Connector(
                organization_id=self._ctx.org_uuid,
                name=name,
                site_id=site_id,
                unit_name=unit_name,
                version=version,
                status=ConnectorStatus.REGISTERED.value,
                metadata_={},
            )
        )
        await self._record("connector.registered", "connector", connector.id, name=name)
        issued = await self._new_credential(
            connector, scopes or DEFAULT_CONNECTOR_SCOPES, expires_at
        )
        await self._session.commit()
        logger.info(
            "connector.registered",
            extra={"event": "connector.registered", "connector_id_new": str(connector.id)},
        )
        return connector, issued

    async def set_enabled(self, raw_id: str, *, enabled: bool) -> Connector:
        connector = await self._connector(raw_id, for_update=True)
        if connector.status == ConnectorStatus.REVOKED.value:
            raise InvalidRequest(
                "A revoked connector cannot be enabled or disabled.", http_status=409
            )
        disabled = connector.status == ConnectorStatus.DISABLED.value
        if enabled and disabled:
            connector.status = ConnectorStatus.REGISTERED.value  # next heartbeat → online
        elif not enabled and not disabled:
            connector.status = ConnectorStatus.DISABLED.value
        else:
            await self._session.commit()
            return connector  # already in the requested state: idempotent no-op
        connector.updated_at = datetime.now(UTC)
        await self._record(
            "connector.enabled" if enabled else "connector.disabled", "connector", connector.id
        )
        await self._session.commit()
        return connector

    async def revoke_connector(self, raw_id: str) -> tuple[Connector, int]:
        connector = await self._connector(raw_id, for_update=True)
        now = datetime.now(UTC)
        revoked = await self._repo.revoke_active_credentials(self._ctx.org_uuid, connector.id, now)
        if connector.status != ConnectorStatus.REVOKED.value:
            connector.status = ConnectorStatus.REVOKED.value
            connector.updated_at = now
            await self._record(
                "connector.revoked", "connector", connector.id, credentials_revoked=revoked
            )
        await self._session.commit()
        return connector, revoked

    # ------------------------------------------------------------ credentials

    async def list_credentials(self, raw_connector_id: str) -> list[ConnectorCredential]:
        connector = await self._connector(raw_connector_id)
        return await self._repo.list_credentials(self._ctx.org_uuid, connector.id)

    async def issue_credential(
        self,
        raw_connector_id: str,
        *,
        scopes: frozenset[Scope] | None,
        expires_at: datetime | None,
    ) -> IssuedCredential:
        connector = await self._connector(raw_connector_id, for_update=True)
        if connector.status == ConnectorStatus.REVOKED.value:
            raise InvalidRequest(
                "Cannot issue credentials for a revoked connector.", http_status=409
            )
        issued = await self._new_credential(
            connector, scopes or DEFAULT_CONNECTOR_SCOPES, expires_at
        )
        await self._session.commit()
        return issued

    async def revoke_credential(self, raw_credential_id: str) -> ConnectorCredential:
        credential = await self._repo.find_credential_for_org(
            self._ctx.org_uuid, _parse_id(raw_credential_id)
        )
        if credential is None:
            raise NotFound("Credential not found.")
        if credential.status != CredentialStatus.REVOKED.value or credential.revoked_at is None:
            credential.status = CredentialStatus.REVOKED.value
            credential.revoked_at = credential.revoked_at or datetime.now(UTC)
            await self._record(
                "connector.credential.revoked",
                "connector_credential",
                credential.id,
                connector_id=str(credential.connector_id),
                token_prefix=credential.token_prefix,
            )
        await self._session.commit()
        return credential
