"""End-to-end tests for the zero-API-key LocalLLMProvider across all 7 agents."""

from datetime import date
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.container import ServiceContainer
from app.llm import LocalLLMProvider
from app.main import create_app
from app.security.auth import AuthenticatedUser, get_current_user
from app.workflows import (
    AnalysisOrchestrator,
    OrchestratorRunRequest,
    build_full_workflow_nodes,
)


async def test_local_provider_runs_sample_1_monthly_budget_end_to_end() -> None:
    provider = LocalLLMProvider()
    orchestrator = AnalysisOrchestrator(build_full_workflow_nodes(provider))
    text = (
        "Aylık net gelirim 52.000 TL. Aralık 2026 döneminde kiraya 15.000 TL, "
        "markete 6.500 TL, faturalara 2.800 TL, ulaşıma 1.800 TL, dışarıda yemeğe 4.200 TL, "
        "aboneliklere 850 TL, alışverişe 3.500 TL, kredi kartı borç ödemesine 4.000 TL ödedim. "
        "Hedefim 100.000 TL acil durum fonu biriktirmek."
    )
    res = await orchestrator.start_analysis(
        OrchestratorRunRequest(
            user_id=uuid4(),
            raw_text=text,
            currency="TRY",
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 31),
        )
    )
    state = res.state
    assert state.status == "completed"
    assert state.critic_status == "approved"
    assert state.metrics is not None
    assert state.metrics.total_income_minor == 5_200_000
    assert state.metrics.total_expense_minor == 3_465_000
    assert state.metrics.total_debt_payment_minor == 400_000
    assert state.metrics.net_cashflow_minor == 1_335_000
    assert len(state.metrics.goals) == 1
    assert len(state.insights) >= 3
    assert len(state.recommendations) >= 1
    assert [t.node_name for t in state.trace] == [
        "extraction",
        "categorization",
        "finance_engine",
        "analysis",
        "risk",
        "savings",
        "critic",
        "report",
    ]


async def test_local_provider_runs_sample_2_short_summary() -> None:
    provider = LocalLLMProvider()
    orchestrator = AnalysisOrchestrator(build_full_workflow_nodes(provider))
    text = (
        "2026-12-01 tarihinde maaşım 45.000 TL yattı. "
        "2026-12-02 kira 16.000 TL ve 2026-12-05 market 4.200 TL harcadım."
    )
    res = await orchestrator.start_analysis(
        OrchestratorRunRequest(user_id=uuid4(), raw_text=text, currency="TRY")
    )
    state = res.state
    assert state.status == "completed"
    assert state.metrics is not None
    assert state.metrics.total_income_minor == 4_500_000
    assert state.metrics.total_expense_minor == 2_020_000
    assert state.metrics.net_cashflow_minor == 2_480_000


async def test_local_provider_pauses_on_ambiguous_sample_3() -> None:
    provider = LocalLLMProvider()
    orchestrator = AnalysisOrchestrator(build_full_workflow_nodes(provider))
    text = "Bu ay dışarıda yemeğe yaklaşık 5 bin harcadım, market tutarını hatırlamıyorum."
    res = await orchestrator.start_analysis(
        OrchestratorRunRequest(
            user_id=uuid4(),
            raw_text=text,
            currency="TRY",
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 31),
        )
    )
    assert res.state.status == "needs_input"
    assert res.state.needs_user_clarification is True
    assert len(res.state.clarifications) >= 2


def test_api_analysis_works_without_any_llm_api_key() -> None:
    settings = Settings(
        app_env="test",
        default_llm_provider="local",
        google_api_key="",
        openai_api_key="",
        anthropic_api_key="",
    )
    app = create_app(settings)
    app.state.container = ServiceContainer(settings)
    user_id = uuid4()

    async def _fake_user() -> AuthenticatedUser:
        return AuthenticatedUser(
            user_id=user_id, email="demo@example.invalid", role="authenticated"
        )

    app.dependency_overrides[get_current_user] = _fake_user
    client = TestClient(app)

    resp = client.post(
        "/api/v1/analysis",
        json={
            "text": "2026-12-01 maaş 52.000 TL. 2026-12-02 kira 15.000 TL, market 6.500 TL.",
            "currency": "TRY",
            "period_start": "2026-12-01",
            "period_end": "2026-12-31",
        },
    )
    assert resp.status_code == 202
    body = resp.json()
    assert body["status"] == "completed"
    assert body["state"]["critic_status"] == "approved"
    assert body["state"]["metrics"]["net_cashflow_minor"] == 3_050_000
