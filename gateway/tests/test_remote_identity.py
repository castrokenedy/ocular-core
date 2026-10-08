"""Remote identity adapter (ADMIN_AUTH_MODE=remote) + dev membership CLI.

The provider is an httpx.MockTransport: no network, no real token. Test tokens are
HS256-signed with a throw-away key — remote mode never verifies the signature locally,
it asks the provider (like the current Readdy/Supabase HS256 tokens without `iss`).
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import jwt
import pytest
from pydantic import ValidationError

from app.cli import create_dev_membership
from app.core.admin_auth import (
    DisabledAdminTokenVerifier,
    JwtAdminTokenVerifier,
    RemoteIdentityVerifier,
    build_admin_verifier,
)
from app.domain.errors import Unauthenticated
from app.main import create_app
from tests.conftest import Seeder, make_settings
from tests.test_auth import assert_error

URL = "https://idp.example.test/auth/v1/user"
APIKEY = "public-anon-key-for-tests-only"
AUDIENCE = "authenticated"
_THROWAWAY_KEY = "remote-mode-never-checks-this-signature-0123456789"
API = "/api/v1/imaging"


class Clock:
    def __init__(self) -> None:
        self.now = time.time()

    def __call__(self) -> float:
        return self.now


def make_token(
    sub: str | None = None, *, aud: Any = AUDIENCE, exp_delta: float | None = 3600, now: float
) -> str:
    claims: dict[str, Any] = {"aud": aud, "email": "someone@example.test", "role": "admin"}
    if sub is not None:
        claims["sub"] = sub
    if exp_delta is not None:
        claims["exp"] = int(now + exp_delta)
    return jwt.encode(claims, _THROWAWAY_KEY, algorithm="HS256")


class Provider:
    """Fake identity provider: answers with whatever the test configures."""

    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []
        self.respond: Callable[[httpx.Request], httpx.Response] = self.echo_sub

    @staticmethod
    def echo_sub(request: httpx.Request) -> httpx.Response:
        token = request.headers["Authorization"].removeprefix("Bearer ")
        sub = jwt.decode(token, options={"verify_signature": False})["sub"]
        return httpx.Response(200, json={"id": sub, "email": "someone@example.test"})

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        return self.respond(request)

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)


@pytest.fixture
def provider() -> Provider:
    return Provider()


@pytest.fixture
def clock() -> Clock:
    return Clock()


def verifier(provider: Provider, clock: Clock, **overrides: Any) -> RemoteIdentityVerifier:
    options: dict[str, Any] = {
        "url": URL,
        "audience": AUDIENCE,
        "apikey": APIKEY,
        "timeout_seconds": 3.0,
        "cache_ttl_seconds": 60,
        "transport": provider.transport,
        "clock": clock,
    }
    return RemoteIdentityVerifier(**(options | overrides))


# ------------------------------------------------------------ remote verification


async def test_valid_token_confirmed_by_the_provider(provider: Provider, clock: Clock) -> None:
    sub = str(uuid.uuid4())
    identity = await verifier(provider, clock).verify(make_token(sub, now=clock.now))
    assert identity.user_id == sub  # only the subject: no org, role or e-mail
    [request] = provider.calls
    assert str(request.url) == URL and request.method == "GET"
    assert request.headers["apikey"] == APIKEY
    assert request.headers["Authorization"].startswith("Bearer ")


@pytest.mark.parametrize("status", [401, 403, 404, 500, 502, 503])
async def test_provider_refusal_or_error_is_401(
    provider: Provider, clock: Clock, status: int
) -> None:
    provider.respond = lambda _r: httpx.Response(status, json={"id": "ignored"})
    with pytest.raises(Unauthenticated):
        await verifier(provider, clock).verify(make_token(str(uuid.uuid4()), now=clock.now))


@pytest.mark.parametrize(
    "error", [httpx.ReadTimeout("slow"), httpx.ConnectTimeout("slow"), httpx.ConnectError("down")]
)
async def test_timeout_and_connection_errors_are_401(
    provider: Provider, clock: Clock, error: Exception
) -> None:
    def fail(_request: httpx.Request) -> httpx.Response:
        raise error

    provider.respond = fail
    with pytest.raises(Unauthenticated):
        await verifier(provider, clock).verify(make_token(str(uuid.uuid4()), now=clock.now))


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=["not", "an", "object"]),
        httpx.Response(200, json={"user": {"id": "nested"}}),  # id missing
        httpx.Response(200, json={"id": None}),
        httpx.Response(200, json={"id": "not-a-uuid"}),
    ],
)
async def test_invalid_provider_responses_are_401(
    provider: Provider, clock: Clock, response: httpx.Response
) -> None:
    provider.respond = lambda _r: response
    with pytest.raises(Unauthenticated):
        await verifier(provider, clock).verify(make_token(str(uuid.uuid4()), now=clock.now))


async def test_provider_identity_must_match_the_token_subject(
    provider: Provider, clock: Clock
) -> None:
    provider.respond = lambda _r: httpx.Response(200, json={"id": str(uuid.uuid4())})
    with pytest.raises(Unauthenticated):
        await verifier(provider, clock).verify(make_token(str(uuid.uuid4()), now=clock.now))


@pytest.mark.parametrize(
    ("sub", "aud", "exp_delta"),
    [
        (None, AUDIENCE, 3600),  # sub missing
        ("not-a-uuid", AUDIENCE, 3600),  # sub invalid
        ("uuid", "anon", 3600),  # wrong audience
        ("uuid", None, 3600),  # audience missing
        ("uuid", AUDIENCE, None),  # exp missing
        ("uuid", AUDIENCE, -1),  # expired
    ],
)
async def test_bad_claims_are_401_without_asking_the_provider(
    provider: Provider, clock: Clock, sub: str | None, aud: Any, exp_delta: float | None
) -> None:
    subject = str(uuid.uuid4()) if sub == "uuid" else sub
    token = make_token(subject, aud=aud, exp_delta=exp_delta, now=clock.now)
    with pytest.raises(Unauthenticated):
        await verifier(provider, clock).verify(token)
    assert provider.calls == []


async def test_audience_list_and_malformed_token(provider: Provider, clock: Clock) -> None:
    sub = str(uuid.uuid4())
    check = verifier(provider, clock)
    token = make_token(sub, aud=["other", AUDIENCE], now=clock.now)
    assert (await check.verify(token)).user_id == sub
    with pytest.raises(Unauthenticated):
        await check.verify("not.a.jwt")


# ------------------------------------------------------------ cache


async def test_cache_reuses_confirmation_under_a_token_fingerprint(
    provider: Provider, clock: Clock
) -> None:
    sub = str(uuid.uuid4())
    token = make_token(sub, now=clock.now)
    check = verifier(provider, clock)
    for _ in range(3):
        assert (await check.verify(token)).user_id == sub
    assert len(provider.calls) == 1  # 2nd and 3rd from cache
    keys = list(check._cache)
    assert keys == [hashlib.sha256(token.encode()).hexdigest()]
    assert all(token not in key and token not in str(value) for key, value in check._cache.items())


async def test_cache_never_outlives_the_token(provider: Provider, clock: Clock) -> None:
    sub = str(uuid.uuid4())
    token = make_token(sub, exp_delta=10, now=clock.now)
    check = verifier(provider, clock, cache_ttl_seconds=600)
    await check.verify(token)
    [(_, valid_until)] = check._cache.values()
    assert valid_until == int(clock.now + 10)  # min(ttl, exp)
    clock.now += 11
    with pytest.raises(Unauthenticated):
        await check.verify(token)
    assert len(provider.calls) == 1  # expired: rejected without trusting the cache


async def test_expired_cache_entry_does_not_authenticate(provider: Provider, clock: Clock) -> None:
    token = make_token(str(uuid.uuid4()), now=clock.now)
    check = verifier(provider, clock, cache_ttl_seconds=5)
    await check.verify(token)
    clock.now += 6  # cache entry expired; the provider has since revoked the session
    provider.respond = lambda _r: httpx.Response(401, json={"msg": "revoked"})
    with pytest.raises(Unauthenticated):
        await check.verify(token)
    assert len(provider.calls) == 2


async def test_cache_is_bounded(provider: Provider, clock: Clock) -> None:
    check = verifier(provider, clock, cache_max_entries=2)
    for _ in range(4):
        await check.verify(make_token(str(uuid.uuid4()), now=clock.now))
    assert len(check._cache) == 2


# ------------------------------------------------------------ logs


async def test_tokens_apikey_and_authorization_never_logged(
    provider: Provider, clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    check = verifier(provider, clock)
    token = make_token(str(uuid.uuid4()), now=clock.now)
    await check.verify(token)
    await check.verify(token)  # cache hit
    provider.respond = lambda _r: httpx.Response(401)
    with pytest.raises(Unauthenticated):
        await check.verify(make_token(str(uuid.uuid4()), now=clock.now))

    def boom(_r: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    provider.respond = boom
    with pytest.raises(Unauthenticated):
        await check.verify(make_token(str(uuid.uuid4()), now=clock.now))

    logged = "\n".join(r.getMessage() + json.dumps(r.__dict__, default=str) for r in caplog.records)
    events = {getattr(r, "event", None) for r in caplog.records}
    assert {"remote_auth.success", "remote_auth.cache_hit"} <= events
    assert {"remote_auth.rejected", "remote_auth.timeout"} <= events
    for secret in (token, token.split(".")[1], APIKEY, "Bearer", "someone@example.test"):
        assert secret not in logged


# ------------------------------------------------------------ modes (explicit, no fallback)


def test_mode_selection_is_explicit(database_url: str) -> None:
    jwks = make_settings(
        database_url,
        admin_jwt_issuer="https://issuer.test",
        admin_jwt_hs256_secret="x" * 40,
        admin_remote_auth_url=URL,  # ignored in jwks mode
    )
    assert jwks.admin_auth_mode == "jwks"  # default
    assert isinstance(build_admin_verifier(jwks), JwtAdminTokenVerifier)

    remote = make_settings(
        database_url,
        admin_auth_mode="remote",
        admin_remote_auth_url=URL,
        admin_remote_auth_apikey=APIKEY,
        admin_jwt_issuer="https://issuer.test",
        admin_jwt_hs256_secret="x" * 40,  # ignored in remote mode
    )
    assert isinstance(build_admin_verifier(remote), RemoteIdentityVerifier)

    with pytest.raises(ValidationError, match="ADMIN_REMOTE_AUTH_URL"):
        make_settings(database_url, admin_auth_mode="remote")
    with pytest.raises(ValidationError):
        make_settings(database_url, admin_auth_mode="auto")
    with pytest.raises(ValidationError, match="https"):
        make_settings(
            database_url,
            OCULAR_ENV="production",
            log_format="json",
            admin_auth_mode="remote",
            admin_remote_auth_url="http://idp.example.test/user",
        )
    assert isinstance(build_admin_verifier(make_settings(database_url)), DisabledAdminTokenVerifier)


async def test_remote_mode_never_falls_back_to_local_jwt(provider: Provider, clock: Clock) -> None:
    """A token the local verifier would accept is still refused when the provider refuses."""
    secret = "x" * 40
    sub = str(uuid.uuid4())
    good_local = jwt.encode(
        {"sub": sub, "aud": AUDIENCE, "iss": "https://issuer.test", "exp": int(clock.now) + 600},
        secret,
        algorithm="HS256",
    )
    local = JwtAdminTokenVerifier(
        issuer="https://issuer.test",
        audience=AUDIENCE,
        algorithms=["HS256"],
        key_resolver=_static_key(secret),
    )
    assert (await local.verify(good_local)).user_id == sub
    provider.respond = lambda _r: httpx.Response(401)
    with pytest.raises(Unauthenticated):
        await verifier(provider, clock).verify(good_local)


async def test_jwks_mode_never_calls_a_remote_provider(provider: Provider) -> None:
    local = JwtAdminTokenVerifier(
        issuer="https://issuer.test",
        audience=AUDIENCE,
        algorithms=["HS256"],
        key_resolver=_static_key("y" * 40),
    )
    token = make_token(str(uuid.uuid4()), now=time.time())  # no iss, other key
    with pytest.raises(Unauthenticated):
        await local.verify(token)
    assert provider.calls == []


def _static_key(key: str) -> Any:
    async def resolve(_token: str, _header: dict[str, Any]) -> str:
        return key

    return resolve


# ------------------------------------------------------------ authorization stays local


@pytest.fixture
async def remote_client(
    database_url: str, db: Any, provider: Provider
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(
        make_settings(
            database_url, admin_auth_mode="remote", admin_remote_auth_url=URL,
            admin_remote_auth_apikey=APIKEY,
        )
    )  # fmt: skip
    async with app.router.lifespan_context(app):
        app.state.admin_verifier = RemoteIdentityVerifier(
            url=URL, audience=AUDIENCE, apikey=APIKEY, transport=provider.transport
        )
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://gw") as client:
            yield client


def auth(sub: str, org: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {make_token(sub, now=time.time())}"}
    if org:
        headers["X-Organization-ID"] = org
    return headers


async def test_remote_identity_then_local_membership(
    remote_client: httpx.AsyncClient, seed: Seeder
) -> None:
    timeline = f"{API}/patients/{uuid.uuid4()}/timeline"
    org_a, org_b = await seed.organization("A"), await seed.organization("B")

    nobody = str(uuid.uuid4())  # authenticated by the provider, no OCULAR membership
    assert_error(await remote_client.get(timeline, headers=auth(nobody)), 403, "FORBIDDEN")

    single = str(uuid.uuid4())
    await seed.member(org_a, single, "physician")
    response = await remote_client.get(timeline, headers=auth(single))  # no org header
    assert response.status_code == 200, response.text

    multi = str(uuid.uuid4())
    await seed.member(org_a, multi, "physician")
    await seed.member(org_b, multi, "physician")
    response = await remote_client.get(timeline, headers=auth(multi))
    assert_error(response, 400, "INVALID_REQUEST")
    assert (await remote_client.get(timeline, headers=auth(multi, org_b))).status_code == 200

    other_org = await seed.organization("C")
    response = await remote_client.get(timeline, headers=auth(single, other_org))
    assert_error(response, 403, "FORBIDDEN")

    rows = await seed.fetch(
        "INSERT INTO imaging_studies (organization_id, study_instance_uid)"
        " VALUES (:o, '1.2.826.0.1.3680043.8.498.77') RETURNING id",
        o=org_b,
    )
    study = rows[0]["id"]
    response = await remote_client.get(f"{API}/studies/{study}", headers=auth(single))
    assert_error(response, 404, "NOT_FOUND")  # cross-organization stays invisible

    assert_error(await remote_client.get(timeline), 401, "UNAUTHENTICATED")


# ------------------------------------------------------------ create-dev-membership


async def test_create_dev_membership(database_url: str, seed: Seeder) -> None:
    settings = make_settings(database_url)
    org, user = uuid.UUID(await seed.organization("Lab")), uuid.uuid4()

    code, report = await create_dev_membership(user, org, "Physician", settings=settings)
    assert (code, report["status"], report["role"]) == (0, "created", "physician")
    code, report = await create_dev_membership(user, org, "physician", settings=settings)
    assert (code, report["status"]) == (0, "exists")
    code, report = await create_dev_membership(user, org, "admin", settings=settings)
    assert (code, report["status"], report["existing_role"]) == (
        4,
        "conflict_other_role",
        "physician",
    )
    rows = await seed.fetch(
        "SELECT role FROM org_members WHERE organization_id = :o AND user_id = :u",
        o=str(org),
        u=str(user),
    )
    assert rows == [{"role": "physician"}]  # one row, role unchanged

    code, report = await create_dev_membership(user, uuid.uuid4(), "physician", settings=settings)
    assert (code, report["status"]) == (3, "organization_not_found")
    code, report = await create_dev_membership(user, org, "superuser", settings=settings)
    assert (code, report["status"]) == (2, "invalid_role")

    production = make_settings(database_url, OCULAR_ENV="production", log_format="json")
    with pytest.raises(SystemExit):
        await create_dev_membership(user, org, "physician", settings=production)
