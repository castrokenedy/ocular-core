"""Admin (user) JWT verification — the Gateway has no login of its own.

Administrators keep authenticating with the existing identity provider
(Supabase Auth today). The Gateway only *verifies* the bearer JWT:
signature, `exp`, `iss`, `aud` and a UUID `sub`. Tenant and role are then
resolved server-side from `org_members` (never from token claims or headers
alone).

`AdminTokenVerifier` is the abstraction; `JwtAdminTokenVerifier` supports
asymmetric keys from a JWKS endpoint (RS256/ES256 — current Supabase projects)
and, optionally, a legacy HS256 shared secret. Tests inject a key resolver.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

import jwt

from app.core.config import Settings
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
