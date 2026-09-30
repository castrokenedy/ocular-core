"""Idempotency fingerprint for ingestion session creation.

The Idempotency-Key alone identifies *an operation*; the fingerprint proves the
retry is *the same operation*. Reusing a key with a different payload is an
IDEMPOTENCY_CONFLICT (409) instead of silently returning a session created for
another exam.

The fingerprint is a SHA-256 over a canonical JSON of the *normalized* request
(defaults applied, whitespace trimmed, keys sorted) plus the authenticated
connector id, so semantically identical retries always match.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

FINGERPRINT_VERSION = "v1"
MAX_IDEMPOTENCY_KEY_LENGTH = 255


def compute_request_fingerprint(connector_id: str, normalized_request: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"v": FINGERPRINT_VERSION, "connector_id": connector_id, "request": normalized_request},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return f"{FINGERPRINT_VERSION}:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"


def normalize_idempotency_key(raw: str | None) -> str | None:
    """Returns the trimmed key, or None when missing/blank/invalid."""
    if raw is None:
        return None
    key = raw.strip()
    if not key or len(key) > MAX_IDEMPOTENCY_KEY_LENGTH or not key.isprintable():
        return None
    return key
