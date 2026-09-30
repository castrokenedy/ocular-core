"""Connector token primitives.

Compatible with the temporary TypeScript adapter (gateway-admin):
  * token      = "oc_live_" + 64 hex chars (32 bytes of CSPRNG entropy)
  * token_hash = SHA-256 hex digest of the full plaintext token
  * token_prefix = first 14 characters (display only)

The plaintext token is never stored and never logged.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass

TOKEN_ENTROPY_BYTES = 32
TOKEN_DISPLAY_PREFIX_LENGTH = 14
_MAX_TOKEN_LENGTH = 256
_TOKEN_BODY = re.compile(r"^[A-Za-z0-9_\-]+$")
_BEARER = re.compile(r"^Bearer\s+(\S+)\s*$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class IssuedToken:
    plaintext: str
    token_hash: str
    token_prefix: str

    def __repr__(self) -> str:  # never leak the plaintext through repr/logging
        return f"IssuedToken(token_prefix={self.token_prefix!r})"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_display_prefix(token: str) -> str:
    return token[:TOKEN_DISPLAY_PREFIX_LENGTH]


def generate_connector_token(prefix: str = "oc_live_") -> IssuedToken:
    plaintext = f"{prefix}{secrets.token_hex(TOKEN_ENTROPY_BYTES)}"
    return IssuedToken(
        plaintext=plaintext,
        token_hash=hash_token(plaintext),
        token_prefix=token_display_prefix(plaintext),
    )


def extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    match = _BEARER.match(authorization.strip())
    return match.group(1) if match else None


def is_well_formed_token(token: str, accepted_prefixes: list[str]) -> bool:
    """Cheap syntactic check before touching the database."""
    if len(token) > _MAX_TOKEN_LENGTH:
        return False
    for prefix in accepted_prefixes:
        if token.startswith(prefix) and len(token) > len(prefix):
            return bool(_TOKEN_BODY.match(token[len(prefix) :]))
    return False
