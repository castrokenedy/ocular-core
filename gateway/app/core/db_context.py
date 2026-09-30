"""PostgreSQL session context for Row-Level Security (defense in depth).

The application always filters by tenant. In addition, every transaction
publishes the authenticated context as transaction-local settings:

    app.organization_id   tenant of the authenticated connector / admin
    app.token_hash        credential lookup key (auth only)
    app.user_id           admin user (Admin API only)

using `set_config(name, value, is_local => true)` — the equivalent of
`SET LOCAL`: the value dies with the transaction, so a pooled connection
(PgBouncer/Supavisor in transaction mode included) never leaks it to the next
request. RLS policies for the `ocular_gateway` role (migration 0004) read them
with `NULLIF(current_setting('app.organization_id', true), '')::uuid`; with no
context set they match nothing (fail closed).

The values are stored in `Session.info` and re-applied by an `after_begin`
listener, because one request may run several transactions (auth commit, then
the use case).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import event, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, SessionTransaction

SETTINGS = {
    "organization_id": "app.organization_id",
    "token_hash": "app.token_hash",
    "user_id": "app.user_id",
}
_INFO_KEY = "ocular_db_context"
_SET = text("SELECT set_config(:name, :value, true)")


def _apply(connection: Connection, values: dict[str, str]) -> None:
    for key, value in values.items():
        connection.execute(_SET, {"name": SETTINGS[key], "value": value})


@event.listens_for(Session, "after_begin")
def _reapply_on_begin(session: Session, _tx: SessionTransaction, connection: Connection) -> None:
    values: dict[str, str] | None = session.info.get(_INFO_KEY)
    if values:
        _apply(connection, values)


async def bind_db_context(session: AsyncSession, **values: Any) -> None:
    """Record context values and apply them to the current transaction, if any."""
    unknown = set(values) - set(SETTINGS)
    if unknown:
        raise ValueError(f"Unknown DB context keys: {sorted(unknown)}")
    stored: dict[str, str] = session.info.setdefault(_INFO_KEY, {})
    clean = {k: str(v) for k, v in values.items() if v is not None}
    stored.update(clean)
    if session.in_transaction():
        connection = await session.connection()
        await connection.run_sync(lambda sync_conn: _apply(sync_conn, clean))
