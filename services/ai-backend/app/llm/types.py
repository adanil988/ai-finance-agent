"""Shared provider-agnostic LLM request, usage, and response schemas."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

ModelProfile = Literal[
    "extraction",
    "categorization",
    "analysis",
    "risk",
    "savings",
    "critic",
    "report",
]


class TokenUsage(BaseModel):
    """Normalized token accounting reported by an LLM provider."""

    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cached_tokens: int = Field(default=0, ge=0)
    thought_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class LLMRequest(BaseModel):
    """Structured generation request sent through the LLMProvider adapter."""

    profile: ModelProfile
    system_prompt: str = Field(min_length=1)
    user_content: str = Field(min_length=1)
    max_output_tokens: int = Field(default=2048, gt=0, le=16_384)
    timeout_seconds: int | None = Field(default=None, gt=0, le=300)


class LLMResponse[T: BaseModel](BaseModel):
    """Validated structured output paired with safe telemetry metadata."""

    data: T
    provider: str
    model_id: str
    usage: TokenUsage
    latency_ms: int = Field(ge=0)
    estimated_cost_usd: Decimal
    repair_attempted: bool = False
    attempts: int = Field(default=1, ge=1)
