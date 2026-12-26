"""Savings Coach Agent with non-judgmental and advice-boundary guardrails (FAZ 9)."""

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agents.base import AgentRunTelemetry, AgentSpec, hash_input_text
from app.finance.models import FinanceMetrics
from app.llm.base import LLMProvider
from app.llm.types import LLMRequest
from app.prompts.savings import (
    SAVINGS_PROMPT_VERSION,
    SAVINGS_SYSTEM_PROMPT,
    build_savings_user_prompt,
)

RecommendationPriority = Literal["low", "medium", "high"]
RecommendationDifficulty = Literal["easy", "moderate", "hard"]

SAVINGS_AGENT_SPEC = AgentSpec(
    name="savings_coach_agent",
    purpose=(
        "Zorunlu giderleri koruyarak, Finance Engine verileriyle sınırlı ve yargısız "
        "tasarruf aksiyon önerileri üretir."
    ),
    prompt_version=SAVINGS_PROMPT_VERSION,
    model_profile="savings",
    allowed_tools=(),
    timeout_seconds=30,
    max_retries=2,
    max_output_tokens=2048,
    safety_rules=(
        "Tahmini aylık tasarruf etkisi isteğe bağlı harcama toplamını aşamaz.",
        "Yatırım ürünü, hisse, kripto, kredi veya vergi tavsiyesi yasaktır.",
        "Yargılayıcı ifade kullanma.",
    ),
)

_FORBIDDEN_ADVICE_RE = re.compile(
    r"(hisse\s+al|kripto\s+al|bitcoin\s+al|coin\s+al|kredi\s+çek|"
    r"şu\s+fonu\s+al|döviz\s+al|kesin\s+kazanç|garanti\s+getiri|"
    r"vergi\s+kaçır|kesin\s+kes|derhal\s+iptal\s+et)",
    re.IGNORECASE,
)


def contains_forbidden_financial_advice(text: str) -> bool:
    """Detect regulated-advice or harsh judgmental phrasing in Turkish text."""
    return bool(_FORBIDDEN_ADVICE_RE.search(text))


class SavingsRecommendationPayload(BaseModel):
    """Single actionable recommendation emitted by Savings Coach Agent."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64)
    title_tr: str = Field(min_length=1, max_length=160)
    rationale_tr: str = Field(min_length=1, max_length=500)
    action_tr: str = Field(min_length=1, max_length=500)
    priority: RecommendationPriority
    difficulty: RecommendationDifficulty
    estimated_monthly_impact_minor: int | None = Field(default=None, ge=0)
    target_goal_title: str | None = Field(default=None, max_length=150)


class SavingsAgentOutput(BaseModel):
    """Structured response envelope for Savings Coach Agent."""

    model_config = ConfigDict(extra="forbid")

    recommendations: list[SavingsRecommendationPayload] = Field(default_factory=list, max_length=6)


class SavingsAgentResult(BaseModel):
    """Guarded savings recommendations with telemetry."""

    recommendations: list[SavingsRecommendationPayload]
    dropped_forbidden_advice: int = Field(default=0, ge=0)
    clamped_impact_count: int = Field(default=0, ge=0)
    telemetry: AgentRunTelemetry


class SavingsCoachAgent:
    """Produces bounded, goal-linked, non-judgmental recommendations via LLMProvider."""

    spec: AgentSpec = SAVINGS_AGENT_SPEC

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def run(self, metrics: FinanceMetrics) -> SavingsAgentResult:
        user_prompt = build_savings_user_prompt(metrics)
        input_hash = hash_input_text(user_prompt)

        request = LLMRequest(
            profile=self.spec.model_profile,
            system_prompt=SAVINGS_SYSTEM_PROMPT,
            user_content=user_prompt,
            max_output_tokens=self.spec.max_output_tokens,
            timeout_seconds=self.spec.timeout_seconds,
        )
        response = await self._provider.generate_structured(request, SavingsAgentOutput)

        max_discretionary = max(0, metrics.non_essential_expense_minor)
        accepted: list[SavingsRecommendationPayload] = []
        seen_titles: set[str] = set()
        dropped = 0
        clamped = 0

        for rec in response.data.recommendations:
            combined = f"{rec.title_tr} {rec.rationale_tr} {rec.action_tr}"
            if contains_forbidden_financial_advice(combined):
                dropped += 1
                continue

            norm_title = rec.title_tr.replace("İ", "i").replace("I", "ı").casefold().strip()
            if norm_title in seen_titles:
                continue
            seen_titles.add(norm_title)

            impact = rec.estimated_monthly_impact_minor
            if impact is not None:
                if max_discretionary == 0:
                    impact = None
                    clamped += 1
                elif impact > max_discretionary:
                    impact = max_discretionary
                    clamped += 1

            accepted.append(rec.model_copy(update={"estimated_monthly_impact_minor": impact}))

        telemetry = AgentRunTelemetry(
            agent_name=self.spec.name,
            prompt_version=self.spec.prompt_version,
            provider=response.provider,
            model_id=response.model_id,
            input_hash=input_hash,
            usage=response.usage,
            latency_ms=response.latency_ms,
            estimated_cost_usd=max(Decimal("0"), response.estimated_cost_usd),
            attempts=response.attempts,
            repair_attempted=response.repair_attempted,
        )
        return SavingsAgentResult(
            recommendations=accepted,
            dropped_forbidden_advice=dropped,
            clamped_impact_count=clamped,
            telemetry=telemetry,
        )
