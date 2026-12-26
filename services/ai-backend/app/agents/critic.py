"""Critic / QA Agent enforcing deterministic safety & consistency rules (FAZ 9)."""

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agents.analysis import contains_unsupported_trend_claim
from app.agents.base import AgentRunTelemetry, AgentSpec, hash_input_text
from app.agents.savings import contains_forbidden_financial_advice
from app.finance.models import FinanceMetrics
from app.llm.base import LLMProvider
from app.llm.types import LLMRequest
from app.prompts.critic import (
    CRITIC_PROMPT_VERSION,
    CRITIC_SYSTEM_PROMPT,
    build_critic_user_prompt,
)

CriticDecision = Literal["approved", "needs_revision", "needs_user_clarification", "needs_review"]

CRITIC_AGENT_SPEC = AgentSpec(
    name="critic_qa_agent",
    purpose="Analiz, risk ve tasarruf çıktılarının tutarlılığını ve güvenlik sınırlarını denetler.",
    prompt_version=CRITIC_PROMPT_VERSION,
    model_profile="critic",
    allowed_tools=(),
    timeout_seconds=30,
    max_retries=2,
    max_output_tokens=1536,
    safety_rules=(
        "Kural ihlali varsa LLM onaylasa dahi needs_revision/needs_review döndür.",
        "Yatırım/kredi/vergi tavsiyesi sızıntısını reddet.",
        "Önceki dönem yokken trend iddiasını reddet.",
    ),
)


class CriticLLMOutput(BaseModel):
    """Structured audit decision emitted by Critic LLM."""

    model_config = ConfigDict(extra="forbid")

    decision: CriticDecision
    issues: list[str] = Field(default_factory=list, max_length=12)


class CriticAgentResult(BaseModel):
    """Final merged Critic QA decision with telemetry."""

    decision: CriticDecision
    issues: list[str]
    deterministic_issues: list[str]
    telemetry: AgentRunTelemetry


def run_deterministic_critic_checks(
    *,
    metrics: FinanceMetrics | None,
    needs_user_clarification: bool,
    insights_texts: list[str],
    risks_texts: list[str],
    recommendations: list[tuple[str, str, int | None]],
) -> list[str]:
    """Run hard, zero-trust quality and compliance checks before trusting LLM approval."""
    issues: list[str] = []
    if metrics is None:
        issues.append("Finance Engine metrikleri eksik.")
        return issues

    if needs_user_clarification:
        issues.append("Kullanıcıdan netleştirme bekleyen belirsiz alanlar mevcut.")

    if not metrics.comparison.has_previous_period:
        for text in [*insights_texts, *risks_texts]:
            if contains_unsupported_trend_claim(text):
                issues.append("Önceki dönem verisi yokken trend/değişim iddiası bulundu.")
                break

    seen_rec_titles: set[str] = set()
    max_discretionary = max(0, metrics.non_essential_expense_minor)
    for title, body, impact_minor in recommendations:
        norm_title = title.replace("İ", "i").replace("I", "ı").casefold().strip()
        if norm_title in seen_rec_titles:
            issues.append(f"Tekrar eden öneri başlığı tespit edildi: {title}")
        seen_rec_titles.add(norm_title)

        if contains_forbidden_financial_advice(f"{title} {body}"):
            issues.append(f"Yasaklı finansal tavsiye veya yargılayıcı ifade: {title}")

        if impact_minor is not None and impact_minor > max_discretionary:
            issues.append(
                f"Önerilen aylık tasarruf etkisi ({impact_minor}) isteğe bağlı harcama "
                f"toplamını ({max_discretionary}) aşıyor: {title}"
            )

    return issues


class CriticAgent:
    """Audits downstream agent outputs combining deterministic rules with LLM review."""

    spec: AgentSpec = CRITIC_AGENT_SPEC

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def run(
        self,
        *,
        metrics: FinanceMetrics | None,
        needs_user_clarification: bool,
        insights: list[dict[str, Any]],
        risks: list[dict[str, Any]],
        recommendations: list[dict[str, Any]],
    ) -> CriticAgentResult:
        det_issues = run_deterministic_critic_checks(
            metrics=metrics,
            needs_user_clarification=needs_user_clarification,
            insights_texts=[
                f"{i.get('observation_tr', '')} {i.get('interpretation_tr', '')}" for i in insights
            ],
            risks_texts=[f"{r.get('title_tr', '')} {r.get('reason_tr', '')}" for r in risks],
            recommendations=[
                (
                    str(rec.get("title_tr", "")),
                    f"{rec.get('rationale_tr', '')} {rec.get('action_tr', '')}",
                    rec.get("estimated_monthly_impact_minor")
                    if isinstance(rec.get("estimated_monthly_impact_minor"), int)
                    else None,
                )
                for rec in recommendations
            ],
        )

        audit_package: dict[str, Any] = {
            "metrics": metrics.model_dump(mode="json") if metrics is not None else None,
            "needs_user_clarification": needs_user_clarification,
            "insights": insights,
            "risks": risks,
            "recommendations": recommendations,
            "deterministic_issues": det_issues,
        }
        user_prompt = build_critic_user_prompt(audit_package)
        input_hash = hash_input_text(user_prompt)

        request = LLMRequest(
            profile=self.spec.model_profile,
            system_prompt=CRITIC_SYSTEM_PROMPT,
            user_content=user_prompt,
            max_output_tokens=self.spec.max_output_tokens,
            timeout_seconds=self.spec.timeout_seconds,
        )
        response = await self._provider.generate_structured(request, CriticLLMOutput)

        combined_issues = list(det_issues)
        for issue in response.data.issues:
            if issue not in combined_issues:
                combined_issues.append(issue)

        decision: CriticDecision = response.data.decision
        if det_issues:
            if needs_user_clarification and len(det_issues) == 1:
                decision = "needs_user_clarification"
            else:
                decision = "needs_revision"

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
        return CriticAgentResult(
            decision=decision,
            issues=combined_issues,
            deterministic_issues=det_issues,
            telemetry=telemetry,
        )
