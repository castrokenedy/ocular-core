"""Admin API: JWT verification, organization context, connector/credential lifecycle."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from app.core.admin_auth import JwtAdminTokenVerifier
from app.core.config import Settings
from app.core.security import hash_token
from tests.conftest import Seeder
from tests.test_auth import assert_error

ISSUER = "https://project.supabase.test/auth/v1"
AUDIENCE = "authenticated"
_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ADMIN = "/api/v1/admin"


def make_jwt(
    sub: str,
    *,
    key: Any = _KEY,
    alg: str = "RS256",
    exp_delta: int = 3600,
    iss: str = ISSUER,
    aud: str = AUDIENCE,
    **extra: Any,
) -> str:
    now = int(time.time())
    claims = {"sub": sub, "iss": iss, "aud": aud, "iat": now, "exp": now + exp_delta, **extra}
    return jwt.encode(claims, key, algorithm=alg, headers={"kid": "test-key"})


def hs256_signed_with_public_key(sub: str) -> str:
    """Classic RS256→HS256 confusion: HMAC keyed with the (public) RSA PEM."""
    pem = _KEY.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )

    def b64(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

    header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    claims = {"sub": sub, "iss": ISSUER, "aud": AUDIENCE, "exp": int(time.time()) + 60}
    payload = b64(json.dumps(claims).encode())
    signature = hmac.new(pem, f"{header}.{payload}".encode(), hashlib.sha256).digest()
    return f"{header}.{payload}.{b64(signature)}"


def bearer(token: str, org: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if org:
        headers["X-Organization-ID"] = org
    return headers


@pytest.fixture
async def admin_client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    public = _KEY.public_key()

    async def resolve(token: str, header: dict[str, Any]) -> Any:
        return public

    app.state.admin_verifier = JwtAdminTokenVerifier(
        issuer=ISSUER, audience=AUDIENCE, algorithms=["RS256"], key_resolver=resolve
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://gateway.test") as c:
        yield c


@pytest.fixture
async def admin(seed: Seeder) -> dict[str, str]:
    org = await seed.organization("Clínica Admin")
    user = str(uuid.uuid4())
    await seed.member(org, user, "admin")
    return {"org": org, "user": user, "token": make_jwt(user)}


async def register(client: httpx.AsyncClient, admin: dict[str, str], **body: Any) -> dict[str, Any]:
    r = await client.post(
        f"{ADMIN}/connectors", headers=bearer(admin["token"]), json={"name": "OCT Sala 1", **body}
    )
    assert r.status_code == 201, r.text
    return dict(r.json())


# ------------------------------------------------------------ authentication


async def test_missing_or_malformed_token(admin_client: httpx.AsyncClient) -> None:
    assert_error(await admin_client.get(f"{ADMIN}/connectors"), 401, "UNAUTHENTICATED")
    r = await admin_client.get(f"{ADMIN}/connectors", headers={"Authorization": "Bearer x.y.z"})
    assert_error(r, 401, "UNAUTHENTICATED")


@pytest.mark.parametrize(
    "token_factory",
    [
        lambda sub: make_jwt(sub, key=_OTHER_KEY),  # wrong signature
        lambda sub: make_jwt(sub, exp_delta=-120),  # expired
        lambda sub: make_jwt(sub, iss="https://evil.test/auth/v1"),
        lambda sub: make_jwt(sub, aud="anon"),
        lambda sub: make_jwt("not-a-uuid"),
        lambda sub: jwt.encode(
            {"sub": sub, "iss": ISSUER, "aud": AUDIENCE}, None, algorithm="none"
        ),
        hs256_signed_with_public_key,  # algorithm confusion attack
    ],
)
async def test_invalid_jwts_are_rejected(
    admin_client: httpx.AsyncClient, admin: dict[str, str], token_factory: Any
) -> None:
    r = await admin_client.get(f"{ADMIN}/connectors", headers=bearer(token_factory(admin["user"])))
    assert_error(r, 401, "UNAUTHENTICATED")


async def test_admin_auth_fails_closed_when_not_configured(
    client: httpx.AsyncClient, admin: dict[str, str]
) -> None:
    """The default test app has no ADMIN_JWT_* configuration."""
    r = await client.get(f"{ADMIN}/connectors", headers=bearer(admin["token"]))
    assert_error(r, 401, "UNAUTHENTICATED")


def test_verifier_config_from_settings(database_url: str) -> None:
    from app.core.admin_auth import (
        DisabledAdminTokenVerifier,
        build_admin_verifier,
    )

    base: dict[str, Any] = {"OCULAR_ENV": "test", "database_url": database_url}
    assert isinstance(build_admin_verifier(Settings(**base)), DisabledAdminTokenVerifier)
    configured = Settings(
        **base, admin_jwt_issuer=ISSUER, admin_jwt_jwks_url=f"{ISSUER}/.well-known/jwks.json"
    )
    assert isinstance(build_admin_verifier(configured), JwtAdminTokenVerifier)
    with pytest.raises(ValueError):
        Settings(**base, admin_jwt_algorithms="RS256,none")


# ------------------------------------------------------------ authorization / org context


async def test_user_without_membership_is_forbidden(
    admin_client: httpx.AsyncClient, seed: Seeder
) -> None:
    """No default-organization fallback (the TS adapter had one)."""
    await seed.organization()
    r = await admin_client.get(f"{ADMIN}/connectors", headers=bearer(make_jwt(str(uuid.uuid4()))))
    assert_error(r, 403, "FORBIDDEN")


async def test_member_role_not_allowed(admin_client: httpx.AsyncClient, seed: Seeder) -> None:
    org, user = await seed.organization(), str(uuid.uuid4())
    await seed.member(org, user, "member")
    r = await admin_client.get(f"{ADMIN}/connectors", headers=bearer(make_jwt(user)))
    assert_error(r, 403, "FORBIDDEN")


async def test_multi_org_user_must_choose_and_only_own_orgs(
    admin_client: httpx.AsyncClient, seed: Seeder
) -> None:
    a, b, foreign = await seed.organization(), await seed.organization(), await seed.organization()
    user = str(uuid.uuid4())
    await seed.member(a, user, "owner")
    await seed.member(b, user, "admin")
    token = make_jwt(user)
    assert_error(
        await admin_client.get(f"{ADMIN}/connectors", headers=bearer(token)), 400, "INVALID_REQUEST"
    )
    assert (
        await admin_client.get(f"{ADMIN}/connectors", headers=bearer(token, b))
    ).status_code == 200
    r = await admin_client.get(f"{ADMIN}/connectors", headers=bearer(token, foreign))
    assert_error(r, 403, "FORBIDDEN")


async def test_org_header_cannot_escalate_single_org_admin(
    admin_client: httpx.AsyncClient, admin: dict[str, str], seed: Seeder
) -> None:
    other = await seed.organization()
    r = await admin_client.get(f"{ADMIN}/connectors", headers=bearer(admin["token"], other))
    assert_error(r, 403, "FORBIDDEN")


# ------------------------------------------------------------ lifecycle


async def test_register_returns_token_once_and_stores_only_hash(
    admin_client: httpx.AsyncClient, client: httpx.AsyncClient, admin: dict[str, str], seed: Seeder
) -> None:
    body = await register(admin_client, admin, siteId="sul", unitName="Unidade Sul")
    token = body["token"]
    assert token.startswith("oc_live_") and len(token) == 72
    assert body["connector"]["organization_id"] == admin["org"]
    assert body["connector"]["status"] == "registered"
    credential = body["credential"]
    assert "token_hash" not in credential and "token" not in credential
    assert credential["token_prefix"] == token[:14]
    assert credential["scopes"] == sorted(
        [
            "connector:identify",
            "connector:heartbeat",
            "ingestion:create",
            "ingestion:read",
            "ingestion:complete",
        ]
    )

    stored = await seed.fetch("SELECT token_hash, token_prefix FROM connector_credentials")
    assert stored == [{"token_hash": hash_token(token), "token_prefix": token[:14]}]

    listed = await admin_client.get(
        f"{ADMIN}/connectors/{body['connector']['id']}/credentials", headers=bearer(admin["token"])
    )
    assert token not in listed.text and hash_token(token) not in listed.text

    # The issued token authenticates the connector with explicit scopes.
    me = await client.get("/api/v1/connectors/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["organizationId"] == admin["org"]

    audits = await seed.fetch("SELECT action, user_id FROM audit_logs ORDER BY created_at")
    assert {a["action"] for a in audits} == {"connector.registered", "connector.credential.issued"}
    assert {str(a["user_id"]) for a in audits} == {admin["user"]}
    events = await seed.fetch("SELECT event_type FROM event_log")
    assert {e["event_type"] for e in events} == {
        "connector.registered",
        "connector.credential.issued",
    }


async def test_list_connectors_is_tenant_scoped(
    admin_client: httpx.AsyncClient, admin: dict[str, str], seed: Seeder
) -> None:
    mine = await register(admin_client, admin)
    await seed.connector()  # another organization
    r = await admin_client.get(f"{ADMIN}/connectors", headers=bearer(admin["token"]))
    assert [c["id"] for c in r.json()["connectors"]] == [mine["connector"]["id"]]
    assert r.json()["connectors"][0]["effective_status"] == "registered"


async def test_other_org_resources_are_not_found(
    admin_client: httpx.AsyncClient, admin: dict[str, str], seed: Seeder
) -> None:
    foreign = await seed.connector()
    h = bearer(admin["token"])
    for method, url in [
        ("POST", f"{ADMIN}/connectors/{foreign.connector_id}/disable"),
        ("POST", f"{ADMIN}/connectors/{foreign.connector_id}/revoke"),
        ("GET", f"{ADMIN}/connectors/{foreign.connector_id}/credentials"),
        ("POST", f"{ADMIN}/connectors/{foreign.connector_id}/credentials"),
        ("POST", f"{ADMIN}/credentials/{foreign.credential_id}/revoke"),
        ("POST", f"{ADMIN}/connectors/not-a-uuid/disable"),
    ]:
        assert_error(await admin_client.request(method, url, headers=h), 404, "NOT_FOUND")
    rows = await seed.fetch(
        "SELECT status FROM connector_credentials WHERE id=:id", id=foreign.credential_id
    )
    assert rows[0]["status"] == "active"


async def test_issue_credential_with_scopes_and_expiry(
    admin_client: httpx.AsyncClient, client: httpx.AsyncClient, admin: dict[str, str]
) -> None:
    cid = (await register(admin_client, admin))["connector"]["id"]
    expires = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    r = await admin_client.post(
        f"{ADMIN}/connectors/{cid}/credentials",
        headers=bearer(admin["token"]),
        json={"scopes": ["connector:identify"], "expiresAt": expires},
    )
    assert r.status_code == 201
    assert r.json()["credential"]["scopes"] == ["connector:identify"]
    assert r.json()["credential"]["expires_at"] is not None
    token = r.json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    assert (await client.get("/api/v1/connectors/me", headers=auth)).status_code == 200
    assert_error(
        await client.post("/api/v1/connectors/heartbeat", headers=auth), 403, "INSUFFICIENT_SCOPE"
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"scopes": ["ingestion:*"]},
        {"scopes": []},
        {"expiresAt": "2020-01-01T00:00:00Z"},
        {"expiresAt": "2030-01-01T00:00:00"},  # naive datetime
    ],
)
async def test_issue_credential_rejects_bad_input(
    admin_client: httpx.AsyncClient, admin: dict[str, str], payload: dict[str, Any]
) -> None:
    cid = (await register(admin_client, admin))["connector"]["id"]
    r = await admin_client.post(
        f"{ADMIN}/connectors/{cid}/credentials", headers=bearer(admin["token"]), json=payload
    )
    assert_error(r, 400, "INVALID_REQUEST")


async def test_revoke_credential_is_immediate_and_idempotent(
    admin_client: httpx.AsyncClient, client: httpx.AsyncClient, admin: dict[str, str], seed: Seeder
) -> None:
    body = await register(admin_client, admin)
    auth = {"Authorization": f"Bearer {body['token']}"}
    assert (await client.get("/api/v1/connectors/me", headers=auth)).status_code == 200
    url = f"{ADMIN}/credentials/{body['credential']['id']}/revoke"
    for _ in range(2):
        r = await admin_client.post(url, headers=bearer(admin["token"]))
        assert r.status_code == 200 and r.json()["revoked"] is True
    assert_error(await client.get("/api/v1/connectors/me", headers=auth), 403, "CONNECTOR_REVOKED")
    revokes = await seed.fetch(
        "SELECT id FROM audit_logs WHERE action='connector.credential.revoked'"
    )
    assert len(revokes) == 1


async def test_disable_and_enable_connector(
    admin_client: httpx.AsyncClient, client: httpx.AsyncClient, admin: dict[str, str]
) -> None:
    body = await register(admin_client, admin)
    cid = body["connector"]["id"]
    auth = {"Authorization": f"Bearer {body['token']}"}
    h = bearer(admin["token"])

    r = await admin_client.post(f"{ADMIN}/connectors/{cid}/disable", headers=h)
    assert r.json()["connector"]["status"] == "disabled"
    assert_error(await client.get("/api/v1/connectors/me", headers=auth), 403, "CONNECTOR_DISABLED")

    r = await admin_client.post(f"{ADMIN}/connectors/{cid}/enable", headers=h)
    assert r.json()["connector"]["status"] == "registered"
    assert (await client.get("/api/v1/connectors/me", headers=auth)).status_code == 200


async def test_revoke_connector_revokes_all_and_is_final(
    admin_client: httpx.AsyncClient, client: httpx.AsyncClient, admin: dict[str, str]
) -> None:
    body = await register(admin_client, admin)
    cid = body["connector"]["id"]
    h = bearer(admin["token"])
    second = await admin_client.post(f"{ADMIN}/connectors/{cid}/credentials", headers=h)
    r = await admin_client.post(f"{ADMIN}/connectors/{cid}/revoke", headers=h)
    assert r.json() == {"revoked": True, "connectorId": cid, "credentialsRevoked": 2}
    for token in (body["token"], second.json()["token"]):
        me = await client.get("/api/v1/connectors/me", headers={"Authorization": f"Bearer {token}"})
        assert_error(me, 403, "CONNECTOR_REVOKED")
    for action in ("enable", "disable"):
        assert_error(
            await admin_client.post(f"{ADMIN}/connectors/{cid}/{action}", headers=h),
            409,
            "INVALID_REQUEST",
        )
    assert_error(
        await admin_client.post(f"{ADMIN}/connectors/{cid}/credentials", headers=h),
        409,
        "INVALID_REQUEST",
    )
    listed = await admin_client.get(f"{ADMIN}/connectors/{cid}/credentials", headers=h)
    assert {c["effective_status"] for c in listed.json()["credentials"]} == {"revoked"}


def test_blank_or_weak_hs256_secret_is_never_used(database_url: str) -> None:
    from app.core.admin_auth import (
        DisabledAdminTokenVerifier,
        build_admin_verifier,
    )

    base: dict[str, Any] = {"OCULAR_ENV": "test", "database_url": database_url}
    blank = Settings(
        **base, admin_jwt_issuer=ISSUER, admin_jwt_hs256_secret="", admin_jwt_jwks_url=""
    )
    assert blank.admin_jwt_hs256_secret is None
    assert isinstance(build_admin_verifier(blank), DisabledAdminTokenVerifier)
    with pytest.raises(ValueError):
        Settings(**base, admin_jwt_issuer=ISSUER, admin_jwt_hs256_secret="short")


async def test_hs256_legacy_secret_works_when_configured(
    app: FastAPI, admin: dict[str, str]
) -> None:
    from app.core.admin_auth import build_admin_verifier

    secret = "s" * 40
    settings = Settings(
        OCULAR_ENV="test",
        database_url=app.state.settings.database_url.get_secret_value(),
        admin_jwt_issuer=ISSUER,
        admin_jwt_hs256_secret=secret,
    )
    app.state.admin_verifier = build_admin_verifier(settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://gw") as c:
        good = make_jwt(admin["user"], key=secret, alg="HS256")
        assert (await c.get(f"{ADMIN}/connectors", headers=bearer(good))).status_code == 200
        forged = make_jwt(admin["user"], key="x" * 40, alg="HS256")
        assert_error(
            await c.get(f"{ADMIN}/connectors", headers=bearer(forged)), 401, "UNAUTHENTICATED"
        )
        rs = make_jwt(admin["user"])  # RS256 without JWKS configured → rejected
        assert_error(await c.get(f"{ADMIN}/connectors", headers=bearer(rs)), 401, "UNAUTHENTICATED")
