from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest

from app.main import create_app
from tests.conftest import UNREACHABLE_DATABASE_URL, make_settings


@pytest.fixture
async def client_without_db() -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings(UNREACHABLE_DATABASE_URL, db_connect_timeout_seconds=1))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://gateway.test") as c:
            yield c


async def test_live_ok(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_live_does_not_depend_on_database(client_without_db: httpx.AsyncClient) -> None:
    response = await client_without_db.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_ready_ok(client: httpx.AsyncClient) -> None:
    response = await client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": "ok"}}


async def test_ready_503_when_database_down_without_leaking_details(
    client_without_db: httpx.AsyncClient,
) -> None:
    response = await client_without_db.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "checks": {"database": "unavailable"}}
    assert "127.0.0.1" not in response.text
    assert "asyncpg" not in response.text


async def test_authenticated_route_returns_database_unavailable_when_db_down(
    client_without_db: httpx.AsyncClient,
) -> None:
    response = await client_without_db.get(
        "/api/v1/connectors/me", headers={"Authorization": "Bearer oc_live_" + "a" * 64}
    )
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "nobody" not in response.text
