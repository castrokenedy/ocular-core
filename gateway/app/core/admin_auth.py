"""Admin (user) JWT verification — the Gateway has no login of its own.

Administrators keep authenticating with the existing identity provider
(Supabase Auth today). The Gateway only *verifies* the bearer JWT:
signature, `exp`, `iss`, `aud` and a UUID `sub`. Tenant and role are then
resolved server-side from `org_members` (never from token claims or headers
alone).

`AdminTokenVerifier` is the abstraction; the mode is chosen explicitly by
ADMIN_AUTH_MODE (no auto-detection, no fallback between modes):

* `jwks`   — `JwtAdminTokenVerifier`: local verification with keys from a JWKS
  endpoint (RS256/ES256, the target OIDC model) or a dev HS256 secret.
* `remote` — `RemoteIdentityVerifier` (TRANSITIONAL): the identity provider
  itself confirms the token through a userinfo-style endpoint. Used while the
  current provider signs HS256 tokens without `iss` and its secret must not
  leave the provider. See docs/IDENTITY_ARCHITECTURE.md.

Both return only the subject (`AdminIdentity.user_id`). Tests inject a key
resolver / an HTTP transport.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, NoReturn, Protocol

import httpx
import jwt

from app.core.config import AdminAuthMode, Settings
from app.core.logging import get_logger
from app.domain.errors import Unauthenticated

logger = get_logger(__name__)

KeyResolver = Callable[[str, dict[str, Any]], Awaitable[Any]]
_LEEWAY_SECONDS = 30


@dataclass(frozen=True, slots=True)
class AdminIdentity:
    user_id: str


class AdminTokenVerifier(Protocol):
    async def verify(self, token: str) -> AdminIdentity: ...


class DisabledAdminTokenVerifier:
    """Used when admin auth is not configured: fail closed."""

    async def verify(self, token: str) -> AdminIdentity:
        raise Unauthenticated()


class JwtAdminTokenVerifier:
    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        algorithms: list[str],
        key_resolver: KeyResolver,
    ) -> None:
        self._issuer = issuer
        self._audience = audience
        self._algorithms = [a for a in algorithms if a.lower() != "none"]
        self._resolve_key = key_resolver

    async def verify(self, token: str) -> AdminIdentity:
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") not in self._algorithms:
                raise Unauthenticated()
            key = await self._resolve_key(token, header)
            claims = jwt.decode(
                token,
                key=key,
                algorithms=self._algorithms,
                audience=self._audience,
                issuer=self._issuer,
                leeway=_LEEWAY_SECONDS,
                options={"require": ["exp", "sub", "iss", "aud"]},
            )
            user_id = str(uuid.UUID(str(claims["sub"])))
        except Unauthenticated:
            raise
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            logger.info(
                "admin.auth.rejected",
                extra={"event": "admin.auth.rejected", "reason": type(exc).__name__},
            )
            raise Unauthenticated() from None
        return AdminIdentity(user_id=user_id)


class RemoteIdentityVerifier:
    """TRANSITIONAL: the identity provider confirms the token; nothing is verified locally.

    1. The unverified payload is read only for cheap pre-checks (UUID `sub`, `aud`,
       unexpired `exp`). It authenticates nobody.
    2. GET `url` with `Authorization: Bearer <token>` (+ the provider's PUBLIC `apikey`).
       Only HTTP 200 with a JSON object whose `id` is a UUID equal to `sub` is accepted.
    3. The result is cached in memory under SHA-256(token) — never the token itself — for
       min(cache_ttl, exp - now): a cached identity never outlives the token.

    Everything else (timeout, connection error, non-200, bad JSON, id/sub mismatch,
    wrong aud, missing/expired exp) fails closed with 401. Tokens, the Authorization
    header, the apikey and payloads are never logged.
    """

    def __init__(
        self,
        *,
        url: str,
        audience: str,
        apikey: str | None = None,
        timeout_seconds: float = 3.0,
        cache_ttl_seconds: int = 60,
        cache_max_entries: int = 10_000,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._url = url
        self._audience = audience
        self._apikey = apikey
        self._timeout = timeout_seconds
        self._cache_ttl = max(0, cache_ttl_seconds)
        self._cache_max = max(1, cache_max_entries)
        self._transport = transport
        self._clock = clock
        # sha256(token) -> (user_id, valid_until as epoch seconds)
        self._cache: OrderedDict[str, tuple[str, float]] = OrderedDict()

    async def verify(self, token: str) -> AdminIdentity:
        now = self._clock()
        subject, exp = self._precheck(token, now)
        fingerprint = hashlib.sha256(token.encode()).hexdigest()
        cached = self._cache.get(fingerprint)
        if cached is not None:
            user_id, valid_until = cached
            if now < valid_until:
                logger.debug("remote_auth.cache_hit", extra={"event": "remote_auth.cache_hit"})
                return AdminIdentity(user_id=user_id)
            del self._cache[fingerprint]

        user_id = await self._ask_provider(token)
        if user_id != subject:
            self._reject("subject_mismatch")
        self._store(fingerprint, user_id, min(now + self._cache_ttl, exp))
        logger.info("remote_auth.success", extra={"event": "remote_auth.success"})
        return AdminIdentity(user_id=user_id)

    # ------------------------------------------------------------ helpers

    def _precheck(self, token: str, now: float) -> tuple[str, float]:
        """Unverified claims: consistency checks only, never authentication."""
        try:
            claims = jwt.decode(token, options={"verify_signature": False})
        except jwt.PyJWTError:
            self._reject("malformed_token")
        try:
            subject = str(uuid.UUID(str(claims["sub"])))
        except (KeyError, ValueError):
            self._reject("invalid_sub")
        audience = claims.get("aud")
        audiences = audience if isinstance(audience, list) else [audience]
        if self._audience not in audiences:
            self._reject("invalid_aud")
        exp = claims.get("exp")
        if isinstance(exp, bool) or not isinstance(exp, int | float):
            self._reject("missing_exp")
        if float(exp) <= now:
            self._reject("expired")
        return subject, float(exp)

    async def _ask_provider(self, token: str) -> str:
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        if self._apikey:
            headers["apikey"] = self._apikey
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport, follow_redirects=False
            ) as client:
                response = await client.get(self._url, headers=headers)
        except httpx.TimeoutException:
            self._reject("timeout", event="remote_auth.timeout")
        except httpx.HTTPError as exc:
            self._reject(type(exc).__name__, event="remote_auth.provider_error")
        if response.status_code >= 500:
            self._reject(
                "provider_5xx", event="remote_auth.provider_error", status=response.status_code
            )
        if response.status_code != 200:
            self._reject("provider_refused", status=response.status_code)
        try:
            body = response.json()
            return str(uuid.UUID(str(body["id"])))
        except (ValueError, KeyError, TypeError):
            self._reject("invalid_provider_response")

    def _store(self, fingerprint: str, user_id: str, valid_until: float) -> None:
        if valid_until <= self._clock():
            return
        self._cache[fingerprint] = (user_id, valid_until)
        self._cache.move_to_end(fingerprint)
        while len(self._cache) > self._cache_max:
            self._cache.popitem(last=False)

    @staticmethod
    def _reject(
        reason: str, *, event: str = "remote_auth.rejected", status: int | None = None
    ) -> NoReturn:
        extra: dict[str, Any] = {"event": event, "reason": reason}
        if status is not None:
            extra["provider_status"] = status
        logger.info(event, extra=extra)
        raise Unauthenticated()


def _jwks_resolver(url: str, timeout: float) -> KeyResolver:
    client = jwt.PyJWKClient(url, cache_keys=True, lifespan=300, timeout=int(max(1, timeout)))

    async def resolve(token: str, header: dict[str, Any]) -> Any:
        # PyJWKClient is blocking (urllib) and caches keys: keep the loop free.
        signing_key = await asyncio.to_thread(client.get_signing_key_from_jwt, token)
        return signing_key.key

    return resolve


def _combined_resolver(settings: Settings) -> KeyResolver:
    jwks = (
        _jwks_resolver(settings.admin_jwt_jwks_url, settings.admin_jwks_timeout_seconds)
        if settings.admin_jwt_jwks_url
        else None
    )
    secret = settings.admin_jwt_hs256_secret

    async def resolve(token: str, header: dict[str, Any]) -> Any:
        if header.get("alg") == "HS256":
            if secret is None:
                raise Unauthenticated()
            return secret.get_secret_value()
        if jwks is None:
            raise Unauthenticated()
        return await jwks(token, header)

    return resolve


def build_admin_verifier(settings: Settings) -> AdminTokenVerifier:
    if settings.admin_auth_mode is AdminAuthMode.REMOTE:
        if not settings.admin_remote_auth_url:  # rejected by Settings too: fail closed
            return DisabledAdminTokenVerifier()
        apikey = settings.admin_remote_auth_apikey
        return RemoteIdentityVerifier(
            url=settings.admin_remote_auth_url,
            audience=settings.admin_jwt_audience,
            apikey=apikey.get_secret_value() if apikey else None,
            timeout_seconds=settings.admin_remote_auth_timeout_seconds,
            cache_ttl_seconds=settings.admin_remote_auth_cache_ttl_seconds,
            cache_max_entries=settings.admin_remote_auth_cache_max_entries,
        )
    if not settings.admin_auth_configured or settings.admin_jwt_issuer is None:
        logger.warning(
            "admin.auth.not_configured",
            extra={"event": "admin.auth.not_configured"},
        )
        return DisabledAdminTokenVerifier()
    algorithms = list(settings.admin_jwt_algorithms)
    if settings.admin_jwt_hs256_secret is not None and "HS256" not in algorithms:
        algorithms.append("HS256")
    return JwtAdminTokenVerifier(
        issuer=settings.admin_jwt_issuer,
        audience=settings.admin_jwt_audience,
        algorithms=algorithms,
        key_resolver=_combined_resolver(settings),
    )
