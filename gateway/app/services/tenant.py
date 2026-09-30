from __future__ import annotations

from typing import Any

from app.domain.connectors.status import ConnectorContext
from app.domain.errors import CrossTenantRequest


def ensure_same_tenant(supplied_organization_id: Any, ctx: ConnectorContext) -> None:
    """A client-supplied organization id is never authority. If present and
    divergent from the token's organization, the request is rejected (403)."""
    if (
        supplied_organization_id is not None
        and str(supplied_organization_id) != ctx.organization_id
    ):
        raise CrossTenantRequest()
