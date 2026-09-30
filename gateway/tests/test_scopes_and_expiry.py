from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.domain.connectors.scopes import (
    Scope,
    format_scopes,
    parse_scopes,
    validate_requested_scopes,
)
from app.main import create_app
from tests.conftest import SESSION_BODY, SeededConnector, Seeder, make_settings
from tests.test_auth import assert_error

SID = "00000000-0000-0000-0000-000000000000"


def calls(c: SeededConnector) -> dict[Scope, tuple[str, str, dict[str, str]]]:
    return {
        Scope.CONNECTOR_IDENTIFY: ("GET", "/api/v1/connectors/me", c.auth),
        Scope.CONNECTOR_HEARTBEAT: ("POST", "/api/v1/connectors/heartbeat", c.auth),
        Scope.INGESTION_CREATE: (
            "POST",
            "/api/v1/ingestion/sessions",
            {**c.auth, "Idempotency-Key": "scope-k"},
        ),
        Scope.INGESTION_READ: ("GET", f"/api/v1/ingestion/sessions/{SID}", c.auth),
        Scope.INGESTION_COMPLETE: ("POST", f"/api/v1/ingestion/sessions/{SID}/complete", c.auth),
    }


# ------------------------------------------------------------ unit


def test_parse_scopes() -> None:
    assert parse_scopes(None, legacy_ingest_enabled=True) == frozenset()
    assert parse_scopes("", legacy_ingest_enabled=True) == frozenset()
    assert parse_scopes("connector:identify bogus *", legacy_ingest_enabled=True) == {
        Scope.CONNECTOR_IDENTIFY
    }
    assert parse_scopes("ingest", legacy_ingest_enabled=True) == frozenset(Scope)
    assert parse_scopes("ingest", legacy_ingest_enabled=False) == frozenset()


def test_requested_scopes_must_be_known_and_non_empty() -> None:
    assert validate_requested_scopes(["ingestion:read"]) == {Scope.INGESTION_READ}
    with pytest.raises(ValueError):
        validate_requested_scopes(["ingestion:*"])
    with pytest.raises(ValueError):
        validate_requested_scopes([])


# ------------------------------------------------------------ enforcement


@pytest.mark.parametrize("granted", list(Scope))
async def test_each_route_requires_its_own_scope(
    client: httpx.AsyncClient, seed: Seeder, granted: Scope
) -> None:
    c = await seed.connector(scope=granted.value)
    for required, (method, url, headers) in calls(c).items():
        response = await client.request(method, url, headers=headers, json=SESSION_BODY)
        if required is granted:
            assert response.status_code != 403, (required, response.text)
        else:
            assert_error(response, 403, "INSUFFICIENT_SCOPE")


@pytest.mark.parametrize("scope", [None, "", "admin", "connector:*"])
async def test_credential_without_valid_scope_is_denied_everywhere(
    client: httpx.AsyncClient, seed: Seeder, scope: str | None
) -> None:
    c = await seed.connector(scope=scope)
    for method, url, headers in calls(c).values():
        response = await client.request(method, url, headers=headers, json=SESSION_BODY)
        assert_error(response, 403, "INSUFFICIENT_SCOPE")


async def test_explicit_full_scope_set_works(client: httpx.AsyncClient, seed: Seeder) -> None:
    c = await seed.connector(scope=format_scopes(frozenset(Scope)))
    created = await client.post(
        "/api/v1/ingestion/sessions", headers={**c.auth, "Idempotency-Key": "k"}, json=SESSION_BODY
    )
    assert created.status_code == 201
    sid = created.json()["session"]["id"]
    done = await client.post(f"/api/v1/ingestion/sessions/{sid}/complete", headers=c.auth)
    assert done.status_code == 202


async def test_scope_does_not_bypass_tenant_isolation(
    client: httpx.AsyncClient, seed: Seeder
) -> None:
    owner = await seed.connector(scope=format_scopes(frozenset(Scope)))
    intruder = await seed.connector(scope=format_scopes(frozenset(Scope)))
    created = await client.post(
        "/api/v1/ingestion/sessions",
        headers={**owner.auth, "Idempotency-Key": "k"},
        json=SESSION_BODY,
    )
    sid = created.json()["session"]["id"]
    response = await client.get(f"/api/v1/ingestion/sessions/{sid}", headers=intruder.auth)
    assert_error(response, 404, "SESSION_NOT_FOUND")


async def test_legacy_ingest_scope_can_be_switched_off(database_url: str, seed: Seeder) -> None:
    c = await seed.connector(scope="ingest")
    app = create_app(make_settings(database_url, legacy_ingest_scope_enabled=False))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://gw") as client:
            response = await client.get("/api/v1/connectors/me", headers=c.auth)
    assert_error(response, 403, "INSUFFICIENT_SCOPE")


# ------------------------------------------------------------ expiration


async def test_expired_credential_is_rejected(client: httpx.AsyncClient, seed: Seeder) -> None:
    c = await seed.connector(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    response = await client.get("/api/v1/connectors/me", headers=c.auth)
    assert_error(response, 401, "CONNECTOR_CREDENTIAL_EXPIRED")
    rows = await seed.fetch(
        "SELECT last_used_at FROM connector_credentials WHERE id=:id", id=c.credential_id
    )
    assert rows[0]["last_used_at"] is None  # a rejected credential is not "used"


async def test_credential_with_future_expiry_works(client: httpx.AsyncClient, seed: Seeder) -> None:
    c = await seed.connector(expires_at=datetime.now(UTC) + timedelta(days=30))
    assert (await client.get("/api/v1/connectors/me", headers=c.auth)).status_code == 200


async def test_credentials_without_expiry_keep_working(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    """Pre-existing credentials have expires_at = NULL (compatibility)."""
    assert (await client.get("/api/v1/connectors/me", headers=connector.auth)).status_code == 200


async def test_revocation_takes_precedence_over_expiry(
    client: httpx.AsyncClient, seed: Seeder
) -> None:
    past = datetime.now(UTC) - timedelta(days=1)
    c = await seed.connector(credential_status="revoked", revoked_at=past, expires_at=past)
    response = await client.get("/api/v1/connectors/me", headers=c.auth)
    assert_error(response, 403, "CONNECTOR_REVOKED")
