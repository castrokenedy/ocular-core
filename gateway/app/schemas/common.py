from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str
    message: str
    requestId: str
    correlationId: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class HealthLiveResponse(BaseModel):
    status: Literal["ok"] = "ok"


class HealthReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: dict[str, str]
