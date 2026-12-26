"""Decimal token cost estimation using official Dec 2026 USD / 1M token rates."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.llm.types import TokenUsage

_ONE_MILLION = Decimal("1000000")
_COST_QUANT = Decimal("0.000001")
_ZERO_COST = Decimal("0.000000")


@dataclass(frozen=True)
class ModelPricing:
    """Per-1M-token USD rates for a model ID."""

    input_per_m: Decimal
    output_per_m: Decimal
    cached_input_per_m: Decimal | None = None


MODEL_PRICING_PER_MILLION_USD: dict[str, ModelPricing] = {
    # Google Gemini (Paid Tier standard rates; Free Tier bills $0)
    "gemini-3.5-flash-lite": ModelPricing(Decimal("0.30"), Decimal("2.50"), Decimal("0.03")),
    "gemini-4-hydrogen": ModelPricing(Decimal("1.50"), Decimal("7.50"), Decimal("0.075")),
    "gemini-4-neon": ModelPricing(Decimal("3.00"), Decimal("15.00"), Decimal("0.15")),
    "gemini-4-carbon": ModelPricing(Decimal("4.00"), Decimal("20.00"), Decimal("0.20")),
    # OpenAI
    "gpt-6-luna": ModelPricing(Decimal("0.10"), Decimal("0.50"), None),
    "gpt-6.1-terra": ModelPricing(Decimal("1.00"), Decimal("5.00"), None),
    "gpt-6.2-sol": ModelPricing(Decimal("2.00"), Decimal("10.00"), Decimal("0.10")),
    "gpt-6.3-astra": ModelPricing(Decimal("8.00"), Decimal("40.00"), Decimal("0.40")),
    # Anthropic Claude (<=100K standard rates)
    "claude-haiku-5-5": ModelPricing(Decimal("0.10"), Decimal("0.50"), Decimal("0.01")),
    "claude-sonnet-5-6": ModelPricing(Decimal("2.00"), Decimal("10.00"), Decimal("0.10")),
    "claude-opus-5-6": ModelPricing(Decimal("4.00"), Decimal("20.00"), Decimal("0.20")),
}


def estimate_cost_usd(model_id: str, usage: TokenUsage) -> Decimal:
    """Estimate call cost in USD using Decimal arithmetic (never binary float)."""
    pricing = MODEL_PRICING_PER_MILLION_USD.get(model_id)
    if pricing is None:
        return _ZERO_COST

    cached_tokens = min(usage.cached_tokens, usage.input_tokens)
    uncached_input = max(0, usage.input_tokens - cached_tokens)
    cached_rate = (
        pricing.cached_input_per_m
        if pricing.cached_input_per_m is not None
        else pricing.input_per_m
    )

    input_cost = (Decimal(uncached_input) * pricing.input_per_m) / _ONE_MILLION
    cached_cost = (Decimal(cached_tokens) * cached_rate) / _ONE_MILLION
    output_cost = (Decimal(usage.output_tokens + usage.thought_tokens) * pricing.output_per_m) / (
        _ONE_MILLION
    )
    return (input_cost + cached_cost + output_cost).quantize(_COST_QUANT, rounding=ROUND_HALF_UP)
