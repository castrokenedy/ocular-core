"""Typed domain/contract errors.

Codes, HTTP statuses and default messages follow GATEWAY_API_CONTRACT.md §8 and
the messages of the temporary TypeScript adapter. The HTTP layer
(app.api.errors) renders them into the standard error envelope.
"""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    CONNECTOR_UNAUTHORIZED = "CONNECTOR_UNAUTHORIZED"
    CONNECTOR_REVOKED = "CONNECTOR_REVOKED"
    CONNECTOR_DISABLED = "CONNECTOR_DISABLED"
    CONNECTOR_CREDENTIAL_EXPIRED = "CONNECTOR_CREDENTIAL_EXPIRED"
    INSUFFICIENT_SCOPE = "INSUFFICIENT_SCOPE"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    INVALID_REQUEST = "INVALID_REQUEST"
    IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
    SESSION_NOT_FOUND = "SESSION_NOT_FOUND"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class GatewayError(Exception):
    code: ErrorCode = ErrorCode.INTERNAL_ERROR
    http_status: int = 500
    default_message: str = "Unexpected internal error."

    def __init__(self, message: str | None = None, *, http_status: int | None = None) -> None:
        self.message = message or self.default_message
        if http_status is not None:
            self.http_status = http_status
        super().__init__(self.message)


class ConnectorUnauthorized(GatewayError):
    code = ErrorCode.CONNECTOR_UNAUTHORIZED
    http_status = 401
    default_message = "Connector authentication failed."


class ConnectorRevoked(GatewayError):
    code = ErrorCode.CONNECTOR_REVOKED
    http_status = 403
    default_message = "Connector credential has been revoked."


class ConnectorDisabled(GatewayError):
    code = ErrorCode.CONNECTOR_DISABLED
    http_status = 403
    default_message = "Connector is disabled or no longer exists."


class ConnectorCredentialExpired(GatewayError):
    code = ErrorCode.CONNECTOR_CREDENTIAL_EXPIRED
    http_status = 401
    default_message = "Connector credential has expired."


class InsufficientScope(GatewayError):
    code = ErrorCode.INSUFFICIENT_SCOPE
    http_status = 403
    default_message = "Connector credential lacks the scope required for this operation."


class InvalidRequest(GatewayError):
    code = ErrorCode.INVALID_REQUEST
    http_status = 400
    default_message = "The request is invalid."


class CrossTenantRequest(InvalidRequest):
    """Client-supplied organization id diverges from the authenticated one."""

    http_status = 403
    default_message = "organizationId does not match the authenticated connector."


class InvalidStateTransition(InvalidRequest):
    http_status = 409

    def __init__(self, current: str, target: str) -> None:
        super().__init__(f"Invalid state transition: '{current}' -> '{target}'.")
        self.current = current
        self.target = target


class PayloadTooLarge(GatewayError):
    code = ErrorCode.PAYLOAD_TOO_LARGE
    http_status = 413
    default_message = "Request body is too large."


class IdempotencyConflict(GatewayError):
    code = ErrorCode.IDEMPOTENCY_CONFLICT
    http_status = 409
    default_message = "Idempotency conflict for this connector."


class SessionNotFound(GatewayError):
    code = ErrorCode.SESSION_NOT_FOUND
    http_status = 404
    default_message = "Ingestion session not found."


class DatabaseUnavailable(GatewayError):
    code = ErrorCode.DATABASE_UNAVAILABLE
    http_status = 503
    default_message = "The service is temporarily unavailable."


class InternalError(GatewayError):
    code = ErrorCode.INTERNAL_ERROR
    http_status = 500
    default_message = "Unexpected internal error."


# --- Admin API (user JWT) — contract §8/§9 --------------------------------------


class Unauthenticated(GatewayError):
    code = ErrorCode.UNAUTHENTICATED
    http_status = 401
    default_message = "Authentication required."


class Forbidden(GatewayError):
    code = ErrorCode.FORBIDDEN
    http_status = 403
    default_message = "You are not allowed to perform this operation."


class NotFound(GatewayError):
    code = ErrorCode.NOT_FOUND
    http_status = 404
    default_message = "Resource not found."
