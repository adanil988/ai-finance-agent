"""Tests for FAZ 9 agents (Analysis, Risk, Savings Coach, Critic) & full wiring."""

import ast
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel

from app.agents import (
    AnalysisAgentOutput,
    AnalysisInsightPayload,
    CriticAgent,
    CriticLLMOutput,
    ExtractedItem,
    ExtractionOutput,
    FinancialAnalysisAgent,
    LLMCategorizationEntry,
    LLMCategorizationOutput,
    RiskAgentOutput,
    RiskAnomalyAgent,
    RiskFlagPayload,
    SavingsAgentOutput,
    SavingsCoachAgent,
    SavingsRecommendationPayload,
)
from app.finance import (
    BudgetInput,
    FinanceMetrics,
    FinanceTransactionInput,
    SavingsGoalInput,
    compute_finance_metrics,
)
from app.llm import LLMRequest, LLMResponse, ModelProfile, TokenUsage
from app.workflows import (
    AnalysisOrchestrator,
    OrchestratorRunRequest,
    build_full_workflow_nodes,
)


class ProfileMockProvider:
    """Mock LLMProvider returning pre-registered responses keyed by ModelProfile."""

    provider_name = "mock"

    def __init__(self, responses: dict[ModelProfile, BaseModel]) -> None:
        self._responses = responses
        self.called_profiles: list[ModelProfile] = []

    def resolve_model(self, profile: ModelProfile) -> str:
        return f"mock-{profile}"

    async def generate_structured[T: BaseModel](
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        self.called_profiles.append(request.profile)
        raw = self._responses[request.profile]
        return LLMResponse(
            data=response_model.model_validate(raw.model_dump()),
            provider=self.provider_name,
            model_id=f"mock-{request.profile}",
            usage=TokenUsage(input_tokens=80, output_tokens=40, total_tokens=120),
            latency_ms=5,
            estimated_cost_usd=Decimal("0.0001"),
            repair_attempted=False,
            attempts=1,
        )


def _sample_metrics(*, with_previous: bool = False) -> FinanceMetrics:
    txs = [
        FinanceTransactionInput(
            id="t1",
            type="income",
            amount_minor=5_200_000,
            currency="TRY",
            category_slug="salary_income",
            category_name="Maaş",
            occurred_at=datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
            is_essential=False,
        ),
        FinanceTransactionInput(
            id="t2",
            type="expense",
            amount_minor=1_500_000,
            currency="TRY",
            category_slug="housing",
            category_name="Konut / Kira",
            occurred_at=datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
            is_essential=True,
        ),
        FinanceTransactionInput(
            id="t3",
            type="expense",
            amount_minor=420_000,
            currency="TRY",
            category_slug="dining_out",
            category_name="Restoran / Dışarıda Yemek",
            occurred_at=datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
            is_essential=False,
        ),
        FinanceTransactionInput(
            id="t4",
            type="debt_payment",
            amount_minor=2_000_000,
            currency="TRY",
            category_slug="debt_payment",
            category_name="Borç",
            occurred_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
            is_essential=True,
        ),
    ]
    prev = (
        [
            FinanceTransactionInput(
                id="p1",
                type="income",
                amount_minor=5_000_000,
                currency="TRY",
                category_slug="salary_income",
                category_name="Maaş",
                occurred_at=datetime(2026, 11, 1, 12, 0, tzinfo=UTC),
            )
        ]
        if with_previous
        else []
    )
    budgets = [
        BudgetInput(
            id="b1",
            category_slug="dining_out",
            category_name="Restoran",
            limit_minor=300_000,
            currency="TRY",
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 31),
        )
    ]
    goals = [
        SavingsGoalInput(
            id="g1",
            title="Acil durum fonu",
            target_minor=10_000_000,
            current_minor=1_000_000,
            currency="TRY",
            target_date=date(2027, 12, 1),
        )
    ]
    return compute_finance_metrics(
        txs,
        currency="TRY",
        budgets=budgets,
        goals=goals,
        previous_transactions=prev,
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        reference_date=date(2026, 12, 1),
    )


async def test_analysis_agent_strips_hallucinated_trends_without_previous_period() -> None:
    metrics = _sample_metrics(with_previous=False)
    provider = ProfileMockProvider(
        {
            "analysis": AnalysisAgentOutput(
                insights=[
                    AnalysisInsightPayload(
                        id="i_bad",
                        metric_id="total_expense_minor",
                        observation_tr="Geçen aya göre harcamalar yüzde 25 arttı.",
                        interpretation_tr="Artış trendi devam ediyor.",
                    ),
                    AnalysisInsightPayload(
                        id="i_good",
                        metric_id="net_cashflow_minor",
                        observation_tr="Net nakit akışı 1280000 minor olarak hesaplandı.",
                        interpretation_tr="Dönem pozitif dengede görünüyor.",
                    ),
                ]
            )
        }
    )
    result = await FinancialAnalysisAgent(provider).run(metrics)
    assert result.dropped_unsupported_trends == 1
    assert any(i.id == "i_good" for i in result.insights)
    assert any(i.metric_id == "comparison.has_previous_period" for i in result.insights)
    assert all(i.id != "i_bad" for i in result.insights)


async def test_risk_agent_merges_deterministic_rules_and_dedupes() -> None:
    metrics = _sample_metrics(with_previous=False)
    provider = ProfileMockProvider(
        {
            "risk": RiskAgentOutput(
                risks=[
                    RiskFlagPayload(
                        id="llm_trend",
                        severity="medium",
                        title_tr="Önceki döneme göre artış",
                        reason_tr="Geçen aya göre harcama artışı var.",
                        evidence_metric_id="total_expense_minor",
                    ),
                    RiskFlagPayload(
                        id="risk_debt_burden",
                        severity="high",
                        title_tr="Borç ödeme yükü takibi",
                        reason_tr="Yinelenen bulgu.",
                        evidence_metric_id="debt_burden.risk_band",
                    ),
                ]
            )
        }
    )
    result = await RiskAnomalyAgent(provider).run(metrics, duplicate_count=2)
    assert result.dropped_unsupported_trends == 1
    ids = [r.id for r in result.risks]
    assert "risk_debt_burden" in ids
    assert ids.count("risk_debt_burden") == 1
    assert "risk_budget_over_dining_out" in ids
    assert "risk_duplicate_candidates" in ids


async def test_savings_agent_blocks_advice_and_clamps_impact_to_discretionary() -> None:
    metrics = _sample_metrics(with_previous=False)
    provider = ProfileMockProvider(
        {
            "savings": SavingsAgentOutput(
                recommendations=[
                    SavingsRecommendationPayload(
                        id="rec_bad",
                        title_tr="Hisse al",
                        rationale_tr="Kesin kazanç için hisse al önerilir.",
                        action_tr="Hemen yatırım yap.",
                        priority="high",
                        difficulty="easy",
                        estimated_monthly_impact_minor=100_000,
                    ),
                    SavingsRecommendationPayload(
                        id="rec_ok",
                        title_tr="Dışarıda yemek bütçesi planlama",
                        rationale_tr="Acil durum fonu hedefi için isteğe bağlı alan mevcut.",
                        action_tr="Haftalık restoran limiti belirleyebilirsiniz.",
                        priority="medium",
                        difficulty="easy",
                        estimated_monthly_impact_minor=999_999,
                        target_goal_title="Acil durum fonu",
                    ),
                ]
            )
        }
    )
    result = await SavingsCoachAgent(provider).run(metrics)
    assert result.dropped_forbidden_advice == 1
    assert result.clamped_impact_count == 1
    assert len(result.recommendations) == 1
    assert result.recommendations[0].estimated_monthly_impact_minor == (
        metrics.non_essential_expense_minor
    )


async def test_critic_overrides_llm_approval_on_rule_violation() -> None:
    metrics = _sample_metrics(with_previous=False)
    provider = ProfileMockProvider(
        {
            "critic": CriticLLMOutput(decision="approved", issues=[]),
        }
    )
    result = await CriticAgent(provider).run(
        metrics=metrics,
        needs_user_clarification=False,
        insights=[
            {
                "observation_tr": "Geçen aya göre yüzde 10 arttı.",
                "interpretation_tr": "Trend olumsuz.",
            }
        ],
        risks=[],
        recommendations=[
            {
                "title_tr": "Kripto al",
                "rationale_tr": "Hızlı getiri.",
                "action_tr": "Bitcoin al.",
                "estimated_monthly_impact_minor": 999_999,
            }
        ],
    )
    assert result.decision == "needs_revision"
    assert len(result.deterministic_issues) == 3


async def test_full_orchestrator_wiring_and_recommendation_decision() -> None:
    provider = ProfileMockProvider(
        {
            "extraction": ExtractionOutput(
                items=[
                    ExtractedItem(
                        kind="income",
                        description="Maaş",
                        amount_minor=5_200_000,
                        currency="TRY",
                        occurred_date=date(2026, 12, 1),
                        confidence=Decimal("0.98"),
                    ),
                    ExtractedItem(
                        kind="expense",
                        description="Restoran",
                        amount_minor=420_000,
                        currency="TRY",
                        occurred_date=date(2026, 12, 5),
                        confidence=Decimal("0.95"),
                    ),
                ]
            ),
            "categorization": LLMCategorizationOutput(
                assignments=[
                    LLMCategorizationEntry(
                        item_index=0,
                        category_slug="salary_income",
                        reason_tr="Gelir.",
                        confidence=Decimal("0.99"),
                    ),
                    LLMCategorizationEntry(
                        item_index=1,
                        category_slug="dining_out",
                        reason_tr="Yemek.",
                        confidence=Decimal("0.94"),
                    ),
                ]
            ),
            "analysis": AnalysisAgentOutput(
                insights=[
                    AnalysisInsightPayload(
                        id="i1",
                        metric_id="net_cashflow_minor",
                        observation_tr="Net nakit akışı pozitiftir.",
                        interpretation_tr="Tasarruf alanı bulunmaktadır.",
                    )
                ]
            ),
            "risk": RiskAgentOutput(risks=[]),
            "savings": SavingsAgentOutput(
                recommendations=[
                    SavingsRecommendationPayload(
                        id="rec-1",
                        title_tr="Restoran harcamasını planlama",
                        rationale_tr="İsteğe bağlı gider kategorisi.",
                        action_tr="Aylık hedef limit belirlenebilir.",
                        priority="medium",
                        difficulty="easy",
                        estimated_monthly_impact_minor=100_000,
                    )
                ]
            ),
            "critic": CriticLLMOutput(decision="approved", issues=[]),
        }
    )
    orchestrator = AnalysisOrchestrator(build_full_workflow_nodes(provider))
    user_id = uuid4()
    res = await orchestrator.start_analysis(
        OrchestratorRunRequest(user_id=user_id, raw_text="Maaş 52000 TL, restoran 4200 TL.")
    )
    assert res.state.status == "completed"
    assert res.state.critic_status == "approved"
    assert len(res.state.recommendations) == 1
    assert res.state.recommendations[0].user_decision == "pending"
    assert set(provider.called_profiles) == {
        "extraction",
        "categorization",
        "analysis",
        "risk",
        "savings",
        "critic",
    }

    updated = await orchestrator.update_recommendation_decision(
        job_id=res.state.job_id,
        user_id=user_id,
        recommendation_id="rec-1",
        decision="accepted",
    )
    assert updated.recommendations[0].user_decision == "accepted"


def test_faz9_agents_do_not_import_provider_sdks() -> None:
    agents_dir = Path(__file__).parent.parent / "app" / "agents"
    for filename in ("analysis.py", "risk.py", "savings.py", "critic.py"):
        tree = ast.parse((agents_dir / filename).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(("google", "openai", "anthropic"))
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(("google", "openai", "anthropic"))
