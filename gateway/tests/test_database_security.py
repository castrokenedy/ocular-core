"""Defense in depth at the database layer (migration 0004 + app/core/db_context.py).

The Gateway runs here as `ocular_gateway_app_test`, a LOGIN role that is only a
member of the NOLOGIN group role `ocular_gateway` (no superuser, no BYPASSRLS).
Every request must work through the RLS policies, and the database itself must
refuse cross-tenant access, missing context, and operations outside the grants.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.security import hash_token
from app.main import create_app
from tests.conftest import SESSION_BODY, SeededConnector, Seeder, make_settings
from tests.test_auth import assert_error

LOGIN_ROLE = "ocular_gateway_app_test"
LOGIN_PASSWORD = "gw_local_test_only"


@pytest.fixture
async def restricted_url(database_url: str, db: AsyncEngine) -> str:
    async with db.begin() as conn:
        await conn.execute(
            text(
                f"""
                DO $$ BEGIN
                  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{LOGIN_ROLE}') THEN
                    CREATE ROLE {LOGIN_ROLE} LOGIN PASSWORD '{LOGIN_PASSWORD}'
                      NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
                  END IF;
                END $$
                """
            )
        )
        await conn.execute(text(f"GRANT ocular_gateway TO {LOGIN_ROLE}"))
        await conn.execute(
            text(f"GRANT CONNECT ON DATABASE {make_url(database_url).database} TO {LOGIN_ROLE}")
        )
    return (
        make_url(database_url)
        .set(username=LOGIN_ROLE, password=LOGIN_PASSWORD)
        .render_as_string(hide_password=False)
    )


@pytest.fixture
async def rls_client(restricted_url: str) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings(restricted_url))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://gw") as c:
            yield c


@pytest.fixture
async def restricted_engine(restricted_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(restricted_url)
    yield engine
    await engine.dispose()


async def _as_gateway(
    engine: AsyncEngine, sql: str, *, context: dict[str, str] | None = None, **params: Any
) -> list[dict[str, Any]]:
    async with engine.begin() as conn:
        for key, value in (context or {}).items():
            await conn.execute(
                text("SELECT set_config(:k, :v, true)"), {"k": f"app.{key}", "v": value}
            )
        result = await conn.execute(text(sql), params)
        return [dict(r._mapping) for r in result] if result.returns_rows else []


# ------------------------------------------------------------ the app works under RLS


async def test_full_connector_flow_runs_as_least_privilege_role(
    rls_client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    auth = connector.auth
    assert (await rls_client.get("/api/v1/connectors/me", headers=auth)).status_code == 200
    hb = await rls_client.post("/api/v1/connectors/heartbeat", headers=auth, json={"queueDepth": 1})
    assert hb.status_code == 200, hb.text
    idem = {**auth, "Idempotency-Key": "rls-1"}
    created = await rls_client.post("/api/v1/ingestion/sessions", headers=idem, json=SESSION_BODY)
    assert created.status_code == 201, created.text
    retry = await rls_client.post("/api/v1/ingestion/sessions", headers=idem, json=SESSION_BODY)
    assert retry.status_code == 200
    sid = created.json()["session"]["id"]
    assert (
        await rls_client.get(f"/api/v1/ingestion/sessions/{sid}", headers=auth)
    ).status_code == 200
    done = await rls_client.post(f"/api/v1/ingestion/sessions/{sid}/complete", headers=auth)
    assert done.status_code == 202, done.text
    replay = await rls_client.post(f"/api/v1/ingestion/sessions/{sid}/complete", headers=auth)
    assert replay.json()["duplicated"] is True
    events = await seed.fetch("SELECT count(*) AS n FROM event_log")
    assert events[0]["n"] >= 3  # INSERT-only grant is enough to append events


async def test_cross_tenant_read_is_blocked_by_the_app_and_by_rls(
    rls_client: httpx.AsyncClient, restricted_engine: AsyncEngine, seed: Seeder
) -> None:
    owner, intruder = await seed.connector(), await seed.connector()
    created = await rls_client.post(
        "/api/v1/ingestion/sessions",
        headers={**owner.auth, "Idempotency-Key": "k"},
        json=SESSION_BODY,
    )
    sid = created.json()["session"]["id"]
    r = await rls_client.get(f"/api/v1/ingestion/sessions/{sid}", headers=intruder.auth)
    assert_error(r, 404, "SESSION_NOT_FOUND")
    # Even a query WITHOUT any tenant filter only sees the context's rows.
    rows = await _as_gateway(
        restricted_engine,
        "SELECT id FROM ingestion_sessions",
        context={"organization_id": intruder.organization_id},
    )
    assert rows == []


async def test_database_fails_closed_without_context(
    restricted_engine: AsyncEngine, connector: SeededConnector, rls_client: httpx.AsyncClient
) -> None:
    await rls_client.post(
        "/api/v1/ingestion/sessions",
        headers={**connector.auth, "Idempotency-Key": "k"},
        json=SESSION_BODY,
    )
    for table in ("connectors", "connector_credentials", "ingestion_sessions", "processing_jobs"):
        assert await _as_gateway(restricted_engine, f"SELECT * FROM {table}") == [], table


async def test_credential_visible_only_through_its_token_hash(
    restricted_engine: AsyncEngine, seed: Seeder
) -> None:
    a, b = await seed.connector(), await seed.connector()
    rows = await _as_gateway(
        restricted_engine,
        "SELECT id FROM connector_credentials",
        context={"token_hash": hash_token(a.token)},
    )
    assert [str(r["id"]) for r in rows] == [a.credential_id]
    assert b.credential_id not in {str(r["id"]) for r in rows}


async def test_insert_into_another_tenant_is_rejected(
    restricted_engine: AsyncEngine, seed: Seeder
) -> None:
    a, b = await seed.connector(), await seed.connector()
    with pytest.raises(DBAPIError, match="row-level security"):
        await _as_gateway(
            restricted_engine,
            "INSERT INTO ingestion_sessions (organization_id, status, idempotency_key) "
            "VALUES (:org, 'created', 'x')",
            context={"organization_id": a.organization_id},
            org=b.organization_id,
        )


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM ingestion_sessions",
        "TRUNCATE ingestion_sessions",
        "UPDATE connector_credentials SET token_hash = 'x'",
        "UPDATE connectors SET organization_id = gen_random_uuid()",
        "SELECT * FROM event_log",
        "SELECT * FROM audit_logs",
        "DELETE FROM audit_logs",
        "SELECT * FROM organizations",
    ],
)
async def test_operations_outside_the_grants_are_denied(
    restricted_engine: AsyncEngine, connector: SeededConnector, sql: str
) -> None:
    with pytest.raises(DBAPIError, match="permission denied"):
        await _as_gateway(
            restricted_engine, sql, context={"organization_id": connector.organization_id}
        )


async def test_transaction_local_context_does_not_leak(restricted_engine: AsyncEngine) -> None:
    org = str(uuid.uuid4())
    async with restricted_engine.connect() as conn:
        await conn.execute(text("SELECT set_config('app.organization_id', :v, true)"), {"v": org})
        assert (
            await conn.execute(text("SELECT gateway_ctx_organization_id()"))
        ).scalar() == uuid.UUID(org)
        await conn.commit()
        # same pooled connection, next transaction: context is gone ('' → NULL)
        assert (await conn.execute(text("SELECT gateway_ctx_organization_id()"))).scalar() is None
        await conn.rollback()


async def test_admin_api_runs_as_least_privilege_role(restricted_url: str, seed: Seeder) -> None:
    from app.core.admin_auth import JwtAdminTokenVerifier
    from tests.test_admin_api import _KEY, AUDIENCE, ISSUER, make_jwt

    org, user = await seed.organization(), str(uuid.uuid4())
    await seed.member(org, user, "owner")
    app = create_app(make_settings(restricted_url))

    async def resolve(token: str, header: dict[str, Any]) -> Any:
        return _KEY.public_key()

    app.state.admin_verifier = JwtAdminTokenVerifier(
        issuer=ISSUER, audience=AUDIENCE, algorithms=["RS256"], key_resolver=resolve
    )
    headers = {"Authorization": f"Bearer {make_jwt(user)}"}
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://gw") as c:
            reg = await c.post("/api/v1/admin/connectors", headers=headers, json={"name": "RLS"})
            assert reg.status_code == 201, reg.text
            cid = reg.json()["connector"]["id"]
            listed = await c.get("/api/v1/admin/connectors", headers=headers)
            assert [x["id"] for x in listed.json()["connectors"]] == [cid]
            cred = reg.json()["credential"]["id"]
            revoked = await c.post(f"/api/v1/admin/credentials/{cred}/revoke", headers=headers)
            assert revoked.status_code == 200, revoked.text
            disabled = await c.post(f"/api/v1/admin/connectors/{cid}/disable", headers=headers)
            assert disabled.status_code == 200, disabled.text
