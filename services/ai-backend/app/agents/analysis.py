"""Financial Analysis Agent grounded strictly in Finance Engine metrics (FAZ 9)."""

import re
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.agents.base import AgentRunTelemetry, AgentSpec, hash_input_text
from app.finance.models import FinanceMetrics
from app.llm.base import LLMProvider
from app.llm.types import LLMRequest
from app.prompts.analysis import (
    ANALYSIS_PROMPT_VERSION,
    ANALYSIS_SYSTEM_PROMPT,
    build_analysis_user_prompt,
)

ANALYSIS_AGENT_SPEC = AgentSpec(
    name="financial_analysis_agent",
    purpose="Doğrulanmış Finance Engine metriklerinden kanıtlı ve nesnel Türkçe içgörüler üretir.",
    prompt_version=ANALYSIS_PROMPT_VERSION,
    model_profile="analysis",
    allowed_tools=(),
    timeout_seconds=30,
    max_retries=2,
    max_output_tokens=2048,
    safety_rules=(
        "Toplam ve oranları yeniden hesaplama.",
        "Önceki dönem verisi yoksa trend, artış veya azalış iddiasında bulunma.",
        "Her içgörü için geçerli bir metric_id alanı döndür.",
    ),
)

_TREND_CLAIM_RE = re.compile(
    r"(geçen aya göre|önceki aya göre|önceki döneme göre|yüzde\s*\d+\s*artt|"
    r"yüzde\s*\d+\s*azald|artış trendi|düşüş trendi)",
    re.IGNORECASE,
)


def contains_unsupported_trend_claim(text: str) -> bool:
    """Detect trend claims in Turkish text when no previous-period baseline exists."""
    return bool(_TREND_CLAIM_RE.search(text))


class AnalysisInsightPayload(BaseModel):
    """Structured insight emitted by the Financial Analysis Agent."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64)
    metric_id: str = Field(min_length=1, max_length=120)
    observation_tr: str = Field(min_length=1, max_length=500)
    interpretation_tr: str = Field(min_length=1, max_length=500)


class AnalysisAgentOutput(BaseModel):
    """Structured response envelope for Financial Analysis Agent."""

    model_config = ConfigDict(extra="forbid")

    insights: list[AnalysisInsightPayload] = Field(default_factory=list, max_length=8)


class AnalysisAgentResult(BaseModel):
    """Guarded analysis insights paired with privacy-safe telemetry."""

    insights: list[AnalysisInsightPayload]
    dropped_unsupported_trends: int = Field(default=0, ge=0)
    telemetry: AgentRunTelemetry


class FinancialAnalysisAgent:
    """Interprets deterministic FinanceMetrics via LLMProvider with trend guardrails."""

    spec: AgentSpec = ANALYSIS_AGENT_SPEC

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def run(self, metrics: FinanceMetrics) -> AnalysisAgentResult:
        """Generate grounded insights and strip hallucinated trends if prior data is absent."""
        user_prompt = build_analysis_user_prompt(metrics)
        input_hash = hash_input_text(user_prompt)

        request = LLMRequest(
            profile=self.spec.model_profile,
            system_prompt=ANALYSIS_SYSTEM_PROMPT,
            user_content=user_prompt,
            max_output_tokens=self.spec.max_output_tokens,
            timeout_seconds=self.spec.timeout_seconds,
        )
        response = await self._provider.generate_structured(request, AnalysisAgentOutput)

        filtered: list[AnalysisInsightPayload] = []
        dropped = 0
        for item in response.data.insights:
            combined = f"{item.observation_tr} {item.interpretation_tr}"
            if not metrics.comparison.has_previous_period and contains_unsupported_trend_claim(
                combined
            ):
                dropped += 1
                continue
            filtered.append(item)

        if not metrics.comparison.has_previous_period and not any(
            i.metric_id == "comparison.has_previous_period" for i in filtered
        ):
            filtered.append(
                AnalysisInsightPayload(
                    id="insight_no_previous_period",
                    metric_id="comparison.has_previous_period",
                    observation_tr=(
                        "Önceki dönem verisi bulunmadığı için trend karşılaştırması yapılmadı."
                    ),
                    interpretation_tr=(
                        "Yeni dönem kayıtları eklendikçe dönemsel değişim izlenebilir."
                    ),
                )
            )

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
        return AnalysisAgentResult(
            insights=filtered,
            dropped_unsupported_trends=dropped,
            telemetry=telemetry,
        )
