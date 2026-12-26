"""Shared agent metadata specification and safe telemetry models (FAZ 6)."""

import hashlib
from dataclasses import dataclass
from decimal import Decimal

from pydantic import BaseModel, Field

from app.llm.types import ModelProfile, TokenUsage


@dataclass(frozen=True)
class AgentSpec:
    """Static definition metadata required for every platform agent (spec Section 4.5)."""

    name: str
    purpose: str
    prompt_version: str
    model_profile: ModelProfile
    allowed_tools: tuple[str, ...]
    timeout_seconds: int
    max_retries: int
    max_output_tokens: int
    safety_rules: tuple[str, ...]


class AgentRunTelemetry(BaseModel):
    """Privacy-safe telemetry recorded per agent execution (never stores raw user text)."""

    agent_name: str
    prompt_version: str
    provider: str
    model_id: str
    input_hash: str = Field(min_length=64, max_length=64)
    usage: TokenUsage
    latency_ms: int = Field(ge=0)
    estimated_cost_usd: Decimal = Field(ge=Decimal("0"))
    attempts: int = Field(ge=0)
    repair_attempted: bool = False
    redacted_pii_types: list[str] = Field(default_factory=list)


def hash_input_text(text: str) -> str:
    """Return the SHA-256 hex digest of input text for safe audit correlation."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
