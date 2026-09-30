from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from tests.conftest import SeededConnector, Seeder


def assert_error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "requestId", "correlationId"}
    assert body["error"]["code"] == code
    assert body["error"]["requestId"]
    assert body["error"]["correlationId"]


async def test_missing_token_is_unauthorized(client: httpx.AsyncClient) -> None:
    assert_error(await client.get("/api/v1/connectors/me"), 401, "CONNECTOR_UNAUTHORIZED")


@pytest.mark.parametrize(
    "header",
    [
        "Basic dXNlcjpwYXNz",
        "Bearer",
        "Bearer ",
        "Bearer not-a-connector-token",
        "Bearer oc_live_",
        "Bearer oc_live_" + "a" * 64,  # well formed, unknown
        "Bearer oc_live_abc def",
        "Bearer oc_test_" + "a" * 64,  # prefix not accepted by config
    ],
)
async def test_invalid_token_is_unauthorized(client: httpx.AsyncClient, header: str) -> None:
    response = await client.get("/api/v1/connectors/me", headers={"Authorization": header})
    assert_error(response, 401, "CONNECTOR_UNAUTHORIZED")


async def test_me_returns_server_side_identity(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    response = await client.get("/api/v1/connectors/me", headers=connector.auth)
    assert response.status_code == 200
    assert response.json() == {
        "connectorId": connector.connector_id,
        "organizationId": connector.organization_id,
        "connectorName": "Connector Recepção — Unidade Sul",
        "scope": "ingest",
        "status": "authenticated",
        # legacy "ingest" expands to the explicit connector scopes (never a wildcard)
        "scopes": [
            "connector:heartbeat",
            "connector:identify",
            "ingestion:complete",
            "ingestion:create",
            "ingestion:read",
        ],
    }
    rows = await seed.fetch(
        "SELECT last_used_at FROM connector_credentials WHERE id = :id", id=connector.credential_id
    )
    assert rows[0]["last_used_at"] is not None


async def test_bearer_scheme_is_case_insensitive(
    client: httpx.AsyncClient, connector: SeededConnector
) -> None:
    response = await client.get(
        "/api/v1/connectors/me", headers={"Authorization": f"bearer {connector.token}"}
    )
    assert response.status_code == 200


async def test_revoked_credential_is_rejected(client: httpx.AsyncClient, seed: Seeder) -> None:
    c = await seed.connector(credential_status="revoked", revoked_at=datetime.now(UTC))
    assert_error(
        await client.get("/api/v1/connectors/me", headers=c.auth), 403, "CONNECTOR_REVOKED"
    )


async def test_credential_with_revoked_at_is_rejected_even_if_status_active(
    client: httpx.AsyncClient, seed: Seeder
) -> None:
    c = await seed.connector(credential_status="active", revoked_at=datetime.now(UTC))
    assert_error(
        await client.get("/api/v1/connectors/me", headers=c.auth), 403, "CONNECTOR_REVOKED"
    )


async def test_revocation_takes_effect_immediately(
    client: httpx.AsyncClient, connector: SeededConnector, seed: Seeder
) -> None:
    assert (await client.get("/api/v1/connectors/me", headers=connector.auth)).status_code == 200
    await seed.execute(
        "UPDATE connector_credentials SET status='revoked', revoked_at=now() WHERE id=:id",
        id=connector.credential_id,
    )
    assert_error(
        await client.get("/api/v1/connectors/me", headers=connector.auth), 403, "CONNECTOR_REVOKED"
    )


async def test_revoked_connector_is_rejected(client: httpx.AsyncClient, seed: Seeder) -> None:
    c = await seed.connector(connector_status="revoked")
    assert_error(
        await client.get("/api/v1/connectors/me", headers=c.auth), 403, "CONNECTOR_REVOKED"
    )


async def test_disabled_connector_is_rejected(client: httpx.AsyncClient, seed: Seeder) -> None:
    c = await seed.connector(connector_status="disabled")
    assert_error(
        await client.get("/api/v1/connectors/me", headers=c.auth), 403, "CONNECTOR_DISABLED"
    )
    # Disabled connectors cannot ingest either.
    response = await client.post(
        "/api/v1/ingestion/sessions", headers={**c.auth, "Idempotency-Key": "k1"}, json={}
    )
    assert_error(response, 403, "CONNECTOR_DISABLED")


async def test_credential_bridging_two_tenants_is_rejected(
    client: httpx.AsyncClient, seed: Seeder
) -> None:
    other_org = await seed.organization("Outra clínica")
    c = await seed.connector(credential_organization_id=other_org)
    assert_error(
        await client.get("/api/v1/connectors/me", headers=c.auth), 403, "CONNECTOR_DISABLED"
    )


async def test_every_protected_route_requires_auth(client: httpx.AsyncClient) -> None:
    sid = "00000000-0000-0000-0000-000000000000"
    calls = [
        client.get("/api/v1/connectors/me"),
        client.post("/api/v1/connectors/heartbeat", json={}),
        client.post("/api/v1/ingestion/sessions", json={}, headers={"Idempotency-Key": "x"}),
        client.get(f"/api/v1/ingestion/sessions/{sid}"),
        client.post(f"/api/v1/ingestion/sessions/{sid}/complete"),
    ]
    for call in calls:
        assert_error(await call, 401, "CONNECTOR_UNAUTHORIZED")
