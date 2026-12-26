"""Comprehensive unit and integration tests for the LangGraph Orchestrator (FAZ 8)."""

import logging
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from pydantic import BaseModel

from app.agents import (
    CategorizationAgent,
    ExtractedItem,
    ExtractionAgent,
    ExtractionOutput,
    LLMCategorizationEntry,
    LLMCategorizationOutput,
)
from app.llm import (
    LLMAuthenticationError,
    LLMProvider,
    LLMRateLimitError,
    LLMRequest,
    LLMResponse,
    ModelProfile,
    TokenUsage,
)
from app.workflows import (
    STANDARD_DISCLAIMER_TR,
    AnalysisOrchestrator,
    AnalysisState,
    CriticDecision,
    OrchestratorRunRequest,
    WorkflowNodes,
)


class SequencedMockProvider:
    """Deterministic mock LLMProvider supporting queued responses or exceptions."""

    provider_name = "mock"

    def __init__(
        self,
        *,
        extraction_seq: list[ExtractionOutput | Exception] | None = None,
        categorization_seq: list[LLMCategorizationOutput | Exception] | None = None,
    ) -> None:
        self._extraction_seq = list(extraction_seq or [])
        self._categorization_seq = list(categorization_seq or [])
        self.extraction_calls = 0
        self.categorization_calls = 0

    def resolve_model(self, profile: ModelProfile) -> str:
        return f"mock-{profile}"

    async def generate_structured[T: BaseModel](
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        item: BaseModel | Exception
        if request.profile == "extraction":
            self.extraction_calls += 1
            if not self._extraction_seq:
                raise RuntimeError("No queued extraction response.")
            item = self._extraction_seq.pop(0)
        elif request.profile == "categorization":
            self.categorization_calls += 1
            if not self._categorization_seq:
                raise RuntimeError("No queued categorization response.")
            item = self._categorization_seq.pop(0)
        else:
            raise RuntimeError(f"Unexpected profile: {request.profile}")

        if isinstance(item, Exception):
            raise item

        validated = response_model.model_validate(item.model_dump())
        return LLMResponse(
            data=validated,
            provider=self.provider_name,
            model_id=f"mock-{request.profile}-v1",
            usage=TokenUsage(input_tokens=100, output_tokens=50, total_tokens=150),
            latency_ms=10,
            estimated_cost_usd=Decimal("0.0001"),
            repair_attempted=False,
            attempts=1,
        )


def _assert_no_floats(obj: Any, path: str = "root") -> None:
    assert not isinstance(obj, float), f"Binary float forbidden at {path}: {obj!r}"
    if isinstance(obj, BaseModel):
        for field_name in type(obj).model_fields:
            _assert_no_floats(getattr(obj, field_name), f"{path}.{field_name}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_floats(v, f"{path}[{k!r}]")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_no_floats(item, f"{path}[{idx}]")


def _sample_extraction_complete() -> ExtractionOutput:
    return ExtractionOutput(
        items=[
            ExtractedItem(
                kind="income",
                description="Aylık net gelir",
                amount_minor=5_200_000,
                currency="TRY",
                occurred_date=date(2026, 12, 1),
                confidence=Decimal("0.98"),
            ),
            ExtractedItem(
                kind="expense",
                description="Kira",
                amount_minor=1_500_000,
                currency="TRY",
                occurred_date=date(2026, 12, 1),
                confidence=Decimal("0.97"),
            ),
            ExtractedItem(
                kind="expense",
                description="Market",
                amount_minor=650_000,
                currency="TRY",
                occurred_date=date(2026, 12, 5),
                confidence=Decimal("0.96"),
            ),
            ExtractedItem(
                kind="debt_payment",
                description="Kredi kartı borcu",
                amount_minor=400_000,
                currency="TRY",
                occurred_date=date(2026, 12, 15),
                confidence=Decimal("0.95"),
            ),
            ExtractedItem(
                kind="saving_goal",
                description="Acil durum fonu",
                amount_minor=10_000_000,
                currency="TRY",
                target_date=date(2027, 12, 1),
                confidence=Decimal("0.94"),
            ),
        ],
        clarifications=[],
        needs_user_clarification=False,
        prompt_injection_detected=False,
    )


def _sample_categorization_complete() -> LLMCategorizationOutput:
    return LLMCategorizationOutput(
        assignments=[
            LLMCategorizationEntry(
                item_index=0,
                category_slug="salary_income",
                reason_tr="Maaş geliri.",
                confidence=Decimal("0.99"),
            ),
            LLMCategorizationEntry(
                item_index=1,
                category_slug="housing",
                reason_tr="Konut kirası.",
                confidence=Decimal("0.98"),
            ),
            LLMCategorizationEntry(
                item_index=2,
                category_slug="groceries",
                reason_tr="Market alışverişi.",
                confidence=Decimal("0.96"),
            ),
            LLMCategorizationEntry(
                item_index=3,
                category_slug="debt_payment",
                reason_tr="Borç ödemesi.",
                confidence=Decimal("0.97"),
            ),
            LLMCategorizationEntry(
                item_index=4,
                category_slug="savings",
                reason_tr="Tasarruf hedefi.",
                confidence=Decimal("0.95"),
            ),
        ]
    )


def _make_nodes(
    provider: LLMProvider,
    **kwargs: Any,
) -> WorkflowNodes:
    return WorkflowNodes(
        extraction_agent=ExtractionAgent(provider),
        categorization_agent=CategorizationAgent(provider),
        **kwargs,
    )


async def test_full_deterministic_happy_path_and_no_raw_text_leak(
    caplog: pytest.LogCaptureFixture,
) -> None:
    provider = SequencedMockProvider(
        extraction_seq=[_sample_extraction_complete()],
        categorization_seq=[_sample_categorization_complete()],
    )
    orchestrator = AnalysisOrchestrator(_make_nodes(provider))
    raw_text = "Aylık net gelirim 52.000 TL. Kira 15.000 TL, market 6.500 TL, borç 4.000 TL."

    with caplog.at_level(logging.INFO):
        result = await orchestrator.start_analysis(
            OrchestratorRunRequest(
                user_id=uuid4(),
                raw_text=raw_text,
                currency="TRY",
                period_start=date(2026, 12, 1),
                period_end=date(2026, 12, 31),
                reference_date=date(2026, 12, 1),
            )
        )

    state = result.state
    _assert_no_floats(state)

    assert result.deduplicated is False
    assert state.status == "completed"
    assert state.critic_status == "approved"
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
    assert state.metrics is not None
    assert state.metrics.total_income_minor == 5_200_000
    assert state.metrics.total_expense_minor == 2_150_000
    assert state.metrics.total_debt_payment_minor == 400_000
    assert state.metrics.net_cashflow_minor == 2_650_000
    assert state.metrics.comparison.has_previous_period is False
    assert len(state.metrics.goals) == 1
    assert state.report is not None
    assert state.report.disclaimer == STANDARD_DISCLAIMER_TR
    assert state.report.net_cashflow_minor == 2_650_000
    assert state.total_tokens == 300
    assert state.total_estimated_cost_usd == Decimal("0.0002")

    # Raw text must never leak into logs or trace entries.
    assert raw_text not in caplog.text
    for entry in state.trace:
        assert raw_text not in entry.model_dump_json()


async def test_individual_nodes_are_independently_testable() -> None:
    provider = SequencedMockProvider(
        extraction_seq=[_sample_extraction_complete()],
        categorization_seq=[_sample_categorization_complete()],
    )
    nodes = _make_nodes(provider)
    state = AnalysisState(
        job_id=uuid4(),
        user_id=uuid4(),
        raw_text="Sentetik test",
        currency="TRY",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        reference_date=date(2026, 12, 1),
    )

    state = state.model_copy(update=await nodes.extraction_node(state))
    assert len(state.extracted_items) == 5

    state = state.model_copy(update=await nodes.categorization_node(state))
    assert len(state.categorized_items) == 5

    state = state.model_copy(update=await nodes.finance_engine_node(state))
    assert state.metrics is not None
    assert state.metrics.total_income_minor == 5_200_000

    state = state.model_copy(update=await nodes.analysis_node(state))
    assert len(state.insights) >= 2

    state = state.model_copy(update=await nodes.risk_node(state))
    assert state.risks == []

    state = state.model_copy(update=await nodes.savings_node(state))
    assert state.recommendations == []

    state = state.model_copy(update=await nodes.critic_node(state))
    assert state.critic_status == "approved"

    state = state.model_copy(update=await nodes.report_node(state))
    assert state.status == "completed"
    assert state.report is not None

    failed_state = state.model_copy(update=await nodes.failure_node(state))
    assert failed_state.status == "failed"
    assert len(failed_state.extracted_items) == 5
    assert failed_state.metrics is not None


async def test_clarification_pause_and_resume_with_checkpoint() -> None:
    missing_currency = ExtractionOutput(
        items=[
            ExtractedItem(
                kind="expense",
                description="Uçak bileti",
                amount_minor=350_000,
                currency=None,
                occurred_date=date(2026, 12, 11),
                confidence=Decimal("0.90"),
            )
        ]
    )
    resolved_extraction = ExtractionOutput(
        items=[
            ExtractedItem(
                kind="expense",
                description="Uçak bileti",
                amount_minor=350_000,
                currency="TRY",
                occurred_date=date(2026, 12, 11),
                confidence=Decimal("0.95"),
            )
        ]
    )
    provider = SequencedMockProvider(
        extraction_seq=[missing_currency, resolved_extraction],
        categorization_seq=[
            LLMCategorizationOutput(
                assignments=[
                    LLMCategorizationEntry(
                        item_index=0,
                        category_slug="transportation",
                        reason_tr="Ulaşım bileti.",
                        confidence=Decimal("0.92"),
                    )
                ]
            )
        ],
    )
    orchestrator = AnalysisOrchestrator(_make_nodes(provider))
    user_id = uuid4()

    paused = await orchestrator.start_analysis(
        OrchestratorRunRequest(
            user_id=user_id,
            raw_text="2026-12-11 uçak bileti 3500",
            currency="TRY",
        )
    )
    assert paused.state.status == "needs_input"
    assert paused.state.needs_user_clarification is True
    assert provider.categorization_calls == 0
    assert [t.node_name for t in paused.state.trace] == ["extraction", "clarification_pause"]

    snapshot = orchestrator.get_checkpoint_state(paused.state.job_id)
    assert snapshot is not None
    assert snapshot.values["status"] == "needs_input"

    resumed = await orchestrator.resume_with_clarifications(
        job_id=paused.state.job_id,
        user_id=user_id,
        answers={"currency": "TRY"},
    )
    assert resumed.state.status == "completed"
    assert resumed.state.clarification_answers == {"currency": "TRY"}
    assert provider.categorization_calls == 1
    assert resumed.state.metrics is not None
    assert resumed.state.metrics.total_expense_minor == 350_000


async def test_idempotency_and_user_ownership_isolation() -> None:
    provider = SequencedMockProvider(
        extraction_seq=[_sample_extraction_complete(), _sample_extraction_complete()],
        categorization_seq=[_sample_categorization_complete(), _sample_categorization_complete()],
    )
    orchestrator = AnalysisOrchestrator(_make_nodes(provider))
    user_a = uuid4()
    user_b = uuid4()

    first = await orchestrator.start_analysis(
        OrchestratorRunRequest(
            user_id=user_a,
            raw_text="Aylık bütçe 1",
            idempotency_key="dec-2026-run",
        )
    )
    duplicate = await orchestrator.start_analysis(
        OrchestratorRunRequest(
            user_id=user_a,
            raw_text="Aylık bütçe 1",
            idempotency_key="dec-2026-run",
        )
    )
    assert duplicate.deduplicated is True
    assert duplicate.state.job_id == first.state.job_id
    assert provider.extraction_calls == 1

    # Different user with same idempotency key gets an independent job.
    other_user = await orchestrator.start_analysis(
        OrchestratorRunRequest(
            user_id=user_b,
            raw_text="Aylık bütçe 1",
            idempotency_key="dec-2026-run",
        )
    )
    assert other_user.deduplicated is False
    assert other_user.state.job_id != first.state.job_id
    assert provider.extraction_calls == 2

    # IDOR protections
    assert await orchestrator.get_job(job_id=first.state.job_id, user_id=user_b) is None
    with pytest.raises(LookupError):
        await orchestrator.resume_with_clarifications(
            job_id=first.state.job_id,
            user_id=user_b,
            answers={"x": "y"},
        )
    with pytest.raises(LookupError):
        await orchestrator.cancel_job(job_id=first.state.job_id, user_id=user_b)


async def test_node_retry_and_failure_preserves_prior_state() -> None:
    async def _no_sleep(_: float) -> None:
        return None

    # 1. Transient rate-limit error recovers via bounded retry
    retry_provider = SequencedMockProvider(
        extraction_seq=[
            LLMRateLimitError(provider="mock", message="429 rate limit"),
            _sample_extraction_complete(),
        ],
        categorization_seq=[_sample_categorization_complete()],
    )
    retry_orch = AnalysisOrchestrator(
        _make_nodes(retry_provider, node_max_retries=1, sleep_fn=_no_sleep)
    )
    ok_res = await retry_orch.start_analysis(
        OrchestratorRunRequest(user_id=uuid4(), raw_text="Geçici hata sonrası başarılı")
    )
    assert ok_res.state.status == "completed"
    assert retry_provider.extraction_calls == 2
    assert ok_res.state.trace[0].attempt == 2

    # 2. Non-retryable auth error in categorization stops cleanly & keeps extracted_items
    fail_provider = SequencedMockProvider(
        extraction_seq=[_sample_extraction_complete()],
        categorization_seq=[
            LLMAuthenticationError(
                provider="mock",
                message="Invalid key sk-1234567890abcdef123456",
            )
        ],
    )
    fail_orch = AnalysisOrchestrator(
        _make_nodes(fail_provider, node_max_retries=2, sleep_fn=_no_sleep)
    )
    fail_res = await fail_orch.start_analysis(
        OrchestratorRunRequest(user_id=uuid4(), raw_text="Kategoride hata")
    )
    assert fail_res.state.status == "failed"
    assert fail_res.state.failed_node == "categorization"
    assert len(fail_res.state.extracted_items) == 5
    assert fail_res.state.errors[0].code == "PROVIDER_AUTH_ERROR"
    assert "sk-1234567890" not in fail_res.state.errors[0].message
    assert fail_provider.categorization_calls == 1
    assert fail_res.state.trace[-1].node_name == "failure"


async def test_critic_revision_is_bounded_to_max_revisions() -> None:
    provider = SequencedMockProvider(
        extraction_seq=[_sample_extraction_complete(), _sample_extraction_complete()],
        categorization_seq=[_sample_categorization_complete(), _sample_categorization_complete()],
    )

    # Case A: rejects once, approves on retry
    calls_a = 0

    async def _critic_once(state: AnalysisState) -> tuple[CriticDecision, list[str]]:
        nonlocal calls_a
        calls_a += 1
        _ = state
        if calls_a == 1:
            return "needs_revision", ["Açıklama netleştirilmeli."]
        return "approved", []

    orch_a = AnalysisOrchestrator(_make_nodes(provider, critic_handler=_critic_once))
    res_a = await orch_a.start_analysis(
        OrchestratorRunRequest(user_id=uuid4(), raw_text="Revizyon 1")
    )
    assert res_a.state.status == "completed"
    assert res_a.state.critic_status == "approved"
    assert res_a.state.revision_count == 1
    assert calls_a == 2

    # Case B: always rejects -> stops at max_revisions=1 and marks needs_review
    calls_b = 0

    async def _critic_always(state: AnalysisState) -> tuple[CriticDecision, list[str]]:
        nonlocal calls_b
        calls_b += 1
        _ = state
        return "needs_revision", ["Kalıcı tutarsızlık."]

    orch_b = AnalysisOrchestrator(_make_nodes(provider, critic_handler=_critic_always))
    res_b = await orch_b.start_analysis(
        OrchestratorRunRequest(user_id=uuid4(), raw_text="Revizyon sınırı")
    )
    assert res_b.state.status == "completed"
    assert res_b.state.critic_status == "needs_review"
    assert res_b.state.needs_user_review is True
    assert res_b.state.revision_count == 1
    assert calls_b == 2
    assert res_b.state.report is not None
    assert res_b.state.report.needs_user_review is True


async def test_cancel_job_lifecycle() -> None:
    provider = SequencedMockProvider(
        extraction_seq=[
            ExtractionOutput(
                items=[
                    ExtractedItem(
                        kind="expense",
                        description="Eksik tutarlı harcama",
                        amount_minor=None,
                        currency="TRY",
                        occurred_date=date(2026, 12, 1),
                        confidence=Decimal("0.85"),
                    )
                ]
            ),
            _sample_extraction_complete(),
        ],
        categorization_seq=[_sample_categorization_complete()],
    )
    orchestrator = AnalysisOrchestrator(_make_nodes(provider))
    user_id = uuid4()

    paused = await orchestrator.start_analysis(
        OrchestratorRunRequest(user_id=user_id, raw_text="Tutar yok")
    )
    assert paused.state.status == "needs_input"
    cancelled = await orchestrator.cancel_job(job_id=paused.state.job_id, user_id=user_id)
    assert cancelled.status == "cancelled"

    completed = await orchestrator.start_analysis(
        OrchestratorRunRequest(user_id=user_id, raw_text="Tam bütçe")
    )
    with pytest.raises(ValueError, match="iptal edilemez"):
        await orchestrator.cancel_job(job_id=completed.state.job_id, user_id=user_id)
