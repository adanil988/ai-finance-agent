"""Common response and standardized error envelopes (spec Section 7.1 & 7.4)."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response body for GET /api/v1/health."""

    status: Literal["ok", "degraded", "error"] = "ok"
    service: str
    version: str
    environment: str
    timestamp: str


class ErrorDetail(BaseModel):
    """Structured detail entry inside an error response."""

    field: str | None = None
    issue: str


class ErrorBody(BaseModel):
    """Standardized error payload without internal traces or secrets."""

    code: str
    message: str
    request_id: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Top-level error wrapper."""

    error: ErrorBody
