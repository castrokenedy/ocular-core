"""Connector authentication — server-side authority (contract §1, SECURITY §1).

Order of checks (first failure wins):
  1. header / token syntax                 → 401 CONNECTOR_UNAUTHORIZED
  2. unknown token_hash                     → 401 CONNECTOR_UNAUTHORIZED
  3. credential revoked                     → 403 CONNECTOR_REVOKED
  4. credential expired (expires_at ≤ now)  → 401 CONNECTOR_CREDENTIAL_EXPIRED
  5. connector missing/disabled/revoked     → 403 CONNECTOR_DISABLED / CONNECTOR_REVOKED
  6. credential ↔ connector tenant mismatch → 403 CONNECTOR_DISABLED
Scope enforcement happens per route (`require_scope`) → 403 INSUFFICIENT_SCOPE.

The lookup is split in two steps so it also works under the RLS policies of the
`ocular_gateway` role: the credential row is visible only through
`app.token_hash`; the connector only through `app.organization_id`.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_context import bind_db_context
from app.core.logging import get_logger
from app.core.security import extract_bearer_token, hash_token, is_well_formed_token
from app.domain.connectors.scopes import Scope, parse_scopes
from app.domain.connectors.status import (
    DISABLED_CONNECTOR_STATUSES,
    REVOKED_CONNECTOR_STATUSES,
    ConnectorContext,
    CredentialStatus,
)
from app.domain.errors import (
    ConnectorCredentialExpired,
    ConnectorDisabled,
    ConnectorRevoked,
    ConnectorUnauthorized,
    InsufficientScope,
)
from app.repositories.connectors import ConnectorRepository

logger = get_logger(__name__)


async def authenticate_connector(
    session: AsyncSession,
    authorization_header: str | None,
    accepted_prefixes: list[str],
    *,
    legacy_ingest_scope_enabled: bool,
) -> ConnectorContext:
    token = extract_bearer_token(authorization_header)
    if token is None or not is_well_formed_token(token, accepted_prefixes):
        raise ConnectorUnauthorized()

    token_hash = hash_token(token)
    await bind_db_context(session, token_hash=token_hash)
    repo = ConnectorRepository(session)
    credential = await repo.find_credential(token_hash)
    if credential is None:
        raise ConnectorUnauthorized()

    now = datetime.now(UTC)
    if credential.status != CredentialStatus.ACTIVE or credential.revoked_at is not None:
        raise ConnectorRevoked()
    if credential.expires_at is not None and credential.expires_at <= now:
        raise ConnectorCredentialExpired()

    await bind_db_context(session, organization_id=credential.organization_id)
    connector = await repo.find_connector(credential.organization_id, credential.connector_id)
    if connector is None:
        # Missing, or belongs to another tenant than the credential (integrity guard).
        logger.warning(
            "connector.auth.connector_unresolved",
            extra={
                "event": "connector.auth.connector_unresolved",
                "credential_id": str(credential.id),
            },
        )
        raise ConnectorDisabled()
    if connector.status in REVOKED_CONNECTOR_STATUSES:
        raise ConnectorRevoked()
    if connector.status in DISABLED_CONNECTOR_STATUSES:
        raise ConnectorDisabled()

    await repo.touch_credential(credential.id, now)
    await session.commit()

    return ConnectorContext(
        connector_id=str(connector.id),
        organization_id=str(credential.organization_id),
        credential_id=str(credential.id),
        connector_name=connector.name,
        scope=credential.scope,
        scopes=parse_scopes(credential.scope, legacy_ingest_enabled=legacy_ingest_scope_enabled),
    )


def ensure_scope(ctx: ConnectorContext, required: Scope) -> None:
    if required not in ctx.scopes:
        logger.info(
            "connector.auth.insufficient_scope",
            extra={"event": "connector.auth.insufficient_scope", "required_scope": required.value},
        )
        raise InsufficientScope()
