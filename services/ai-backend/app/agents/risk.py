"""Risk & Anomaly Agent merging deterministic rules with LLM reasoning (FAZ 9)."""

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agents.analysis import contains_unsupported_trend_claim
from app.agents.base import AgentRunTelemetry, AgentSpec, hash_input_text
from app.finance.models import FinanceMetrics
from app.llm.base import LLMProvider
from app.llm.types import LLMRequest
from app.prompts.risk import RISK_PROMPT_VERSION, RISK_SYSTEM_PROMPT, build_risk_user_prompt

RiskSeverity = Literal["info", "low", "medium", "high"]
_WHITESPACE_RE = re.compile(r"\s+")

RISK_AGENT_SPEC = AgentSpec(
    name="risk_anomaly_agent",
    purpose="Kanıtlı finansal risk ve veri tutarsızlıklarını belirler.",
    prompt_version=RISK_PROMPT_VERSION,
    model_profile="risk",
    allowed_tools=(),
    timeout_seconds=30,
    max_retries=2,
    max_output_tokens=2048,
    safety_rules=(
        "Her risk bulgusu somut evidence_metric_id ile desteklenmelidir.",
        "Önceki dönem verisi yoksa trend riski üretme.",
        "Aynı bulguyu farklı başlıklarla tekrarlama.",
    ),
)


class RiskFlagPayload(BaseModel):
    """Structured risk finding emitted by the Risk & Anomaly Agent."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64)
    severity: RiskSeverity
    title_tr: str = Field(min_length=1, max_length=160)
    reason_tr: str = Field(min_length=1, max_length=500)
    evidence_metric_id: str = Field(min_length=1, max_length=120)


class RiskAgentOutput(BaseModel):
    """Structured response envelope for Risk & Anomaly Agent."""

    model_config = ConfigDict(extra="forbid")

    risks: list[RiskFlagPayload] = Field(default_factory=list, max_length=10)


class RiskAgentResult(BaseModel):
    """Merged, deduplicated, evidence-backed risk flags with telemetry."""

    risks: list[RiskFlagPayload]
    dropped_unsupported_trends: int = Field(default=0, ge=0)
    telemetry: AgentRunTelemetry


def _normalize_title(title: str) -> str:
    return _WHITESPACE_RE.sub(" ", title.replace("İ", "i").replace("I", "ı").casefold()).strip()


def evaluate_deterministic_risks(
    metrics: FinanceMetrics,
    *,
    duplicate_count: int = 0,
) -> list[RiskFlagPayload]:
    """Rule-based risk evaluation strictly grounded in Finance Engine metrics."""
    risks: list[RiskFlagPayload] = []

    if metrics.net_cashflow_minor < 0:
        risks.append(
            RiskFlagPayload(
                id="risk_negative_cashflow",
                severity="high",
                title_tr="Negatif net nakit akışı",
                reason_tr=(
                    f"Dönem net nakit akışı {metrics.net_cashflow_minor} minor "
                    f"({metrics.currency}) olarak hesaplandı."
                ),
                evidence_metric_id="net_cashflow_minor",
            )
        )

    if metrics.debt_burden.risk_band in ("moderate", "elevated", "high", "no_income_baseline"):
        band = metrics.debt_burden.risk_band
        severity: RiskSeverity = (
            "high"
            if band in ("high", "no_income_baseline")
            else ("medium" if band == "elevated" else "low")
        )
        risks.append(
            RiskFlagPayload(
                id="risk_debt_burden",
                severity=severity,
                title_tr="Borç ödeme yükü takibi",
                reason_tr=(
                    f"Borç risk bandı '{band}' "
                    f"(toplam borç ödemesi: {metrics.debt_burden.total_debt_payment_minor} minor)."
                ),
                evidence_metric_id="debt_burden.risk_band",
            )
        )

    for budget in metrics.budgets:
        if budget.status == "over_budget":
            risks.append(
                RiskFlagPayload(
                    id=f"risk_budget_over_{budget.category_slug or 'overall'}",
                    severity="medium",
                    title_tr=f"Bütçe aşımı: {budget.category_name}",
                    reason_tr=(
                        f"Gerçekleşen {budget.actual_minor} minor, "
                        f"limit {budget.limit_minor} minor (%{budget.utilization_pct})."
                    ),
                    evidence_metric_id=f"budget:{budget.category_slug or 'overall'}",
                )
            )
        elif budget.status == "near_limit":
            risks.append(
                RiskFlagPayload(
                    id=f"risk_budget_near_{budget.category_slug or 'overall'}",
                    severity="low",
                    title_tr=f"Bütçe limitine yaklaşma: {budget.category_name}",
                    reason_tr=(
                        f"Bütçe kullanımı %{budget.utilization_pct} seviyesindedir "
                        f"({budget.actual_minor}/{budget.limit_minor} minor)."
                    ),
                    evidence_metric_id=f"budget:{budget.category_slug or 'overall'}",
                )
            )

    if duplicate_count > 0:
        risks.append(
            RiskFlagPayload(
                id="risk_duplicate_candidates",
                severity="info",
                title_tr="Mükerrer işlem adayları",
                reason_tr=(
                    f"{duplicate_count} adet tekrar eden işlem adayı tespit edildi; "
                    "onay öncesi kontrol edilmesi önerilir."
                ),
                evidence_metric_id="transaction_count",
            )
        )

    if metrics.approximate_count > 0:
        risks.append(
            RiskFlagPayload(
                id="risk_approximate_amounts",
                severity="info",
                title_tr="Yaklaşık tutarlı kayıtlar",
                reason_tr=(
                    f"{metrics.approximate_count} işlem yaklaşık tutar olarak işaretlendi; "
                    "kesin tutarlarla güncellenebilir."
                ),
                evidence_metric_id="approximate_count",
            )
        )

    return risks


class RiskAnomalyAgent:
    """Combines deterministic risk thresholds with LLM anomaly explanations."""

    spec: AgentSpec = RISK_AGENT_SPEC

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def run(
        self,
        metrics: FinanceMetrics,
        *,
        duplicate_count: int = 0,
    ) -> RiskAgentResult:
        user_prompt = build_risk_user_prompt(metrics, duplicate_count=duplicate_count)
        input_hash = hash_input_text(user_prompt)

        request = LLMRequest(
            profile=self.spec.model_profile,
            system_prompt=RISK_SYSTEM_PROMPT,
            user_content=user_prompt,
            max_output_tokens=self.spec.max_output_tokens,
            timeout_seconds=self.spec.timeout_seconds,
        )
        response = await self._provider.generate_structured(request, RiskAgentOutput)

        merged: list[RiskFlagPayload] = []
        seen_keys: set[tuple[str, str]] = set()
        seen_titles: set[str] = set()

        for det_risk in evaluate_deterministic_risks(metrics, duplicate_count=duplicate_count):
            merged.append(det_risk)
            seen_keys.add((det_risk.id, det_risk.evidence_metric_id))
            seen_titles.add(_normalize_title(det_risk.title_tr))

        dropped = 0
        for item in response.data.risks:
            combined = f"{item.title_tr} {item.reason_tr}"
            if not metrics.comparison.has_previous_period and contains_unsupported_trend_claim(
                combined
            ):
                dropped += 1
                continue
            norm_title = _normalize_title(item.title_tr)
            if (item.id, item.evidence_metric_id) in seen_keys or norm_title in seen_titles:
                continue
            seen_keys.add((item.id, item.evidence_metric_id))
            seen_titles.add(norm_title)
            merged.append(item)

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
        return RiskAgentResult(
            risks=merged,
            dropped_unsupported_trends=dropped,
            telemetry=telemetry,
        )
