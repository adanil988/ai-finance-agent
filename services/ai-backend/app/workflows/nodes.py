"""Individually testable LangGraph workflow nodes with bounded retry and tracing (FAZ 8)."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from datetime import time as dt_time
from decimal import Decimal
from typing import Any, Protocol

from app.agents.analysis import FinancialAnalysisAgent
from app.agents.categorization import (
    DEFAULT_CATEGORIZATION_CONFIDENCE_THRESHOLD,
    CategorizationAgent,
    CategorizationInput,
    CategorizationItemInput,
)
from app.agents.critic import CriticAgent
from app.agents.extraction import ExtractionAgent, ExtractionInput
from app.agents.risk import RiskAnomalyAgent
from app.agents.savings import SavingsCoachAgent
from app.finance.categories import build_active_category_map
from app.finance.engine import compute_finance_metrics
from app.finance.models import FinanceTransactionInput, SavingsGoalInput
from app.llm.base import LLMProvider
from app.llm.errors import LLMError, sanitize_error_message
from app.llm.types import TokenUsage
from app.repositories.category_overrides import CategoryOverrideStore
from app.schemas.finance import TransactionType
from app.workflows.state import (
    STANDARD_DISCLAIMER_TR,
    AgentError,
    AgentTraceEntry,
    AnalysisInsight,
    AnalysisState,
    CriticDecision,
    ReportDraft,
    RiskFlag,
    SavingsRecommendation,
)

logger = logging.getLogger(__name__)
SleepFn = Callable[[float], Awaitable[None]]


class AnalysisNodeHandler(Protocol):
    """Pluggable handler for the Analysis node (default deterministic; LLM in FAZ 9)."""

    async def __call__(self, state: AnalysisState) -> list[AnalysisInsight]: ...


class RiskNodeHandler(Protocol):
    """Pluggable handler for the Risk & Anomaly node (default deterministic; LLM in FAZ 9)."""

    async def __call__(self, state: AnalysisState) -> list[RiskFlag]: ...


class SavingsNodeHandler(Protocol):
    """Pluggable handler for the Savings Coach node (default safe empty; LLM in FAZ 9)."""

    async def __call__(self, state: AnalysisState) -> list[SavingsRecommendation]: ...


class CriticNodeHandler(Protocol):
    """Pluggable handler for the Critic QA node (default structural check; LLM in FAZ 9)."""

    async def __call__(self, state: AnalysisState) -> tuple[CriticDecision, list[str]]: ...


async def default_analysis_handler(state: AnalysisState) -> list[AnalysisInsight]:
    """Produce deterministic, evidence-backed insights strictly from Finance Engine metrics."""
    metrics = state.metrics
    if metrics is None:
        return []

    insights: list[AnalysisInsight] = [
        AnalysisInsight(
            id="insight_cashflow_balance",
            metric_id="net_cashflow_minor",
            observation_tr=(
                f"Toplam gelir {metrics.total_income_minor} minor, toplam gider "
                f"{metrics.total_expense_minor} minor, net nakit akışı "
                f"{metrics.net_cashflow_minor} minor ({metrics.currency})."
            ),
            interpretation_tr=(
                "Net nakit akışı pozitif veya dengede görünüyor."
                if metrics.net_cashflow_minor >= 0
                else "Dönem içinde çıkışlar toplam geliri aşmıştır."
            ),
        )
    ]

    if metrics.categories:
        top_cat = metrics.categories[0]
        insights.append(
            AnalysisInsight(
                id="insight_top_category",
                metric_id=f"category:{top_cat.category_slug}",
                observation_tr=(
                    f"En yüksek harcama kategorisi '{top_cat.category_name}' "
                    f"({top_cat.total_minor} minor, çıkış payı %{top_cat.share_of_outflow_pct})."
                ),
                interpretation_tr=(
                    "Zorunlu bir kategori olduğu için bütçe planlamasında öncelikli izlenmelidir."
                    if top_cat.is_essential
                    else "İsteğe bağlı bir kategori olduğundan bütçe hedefiyle karşılaştırılabilir."
                ),
            )
        )

    if not metrics.comparison.has_previous_period:
        insights.append(
            AnalysisInsight(
                id="insight_no_previous_period",
                metric_id="comparison.has_previous_period",
                observation_tr=(
                    "Önceki dönem verisi bulunmadığı için trend karşılaştırması yapılmadı."
                ),
                interpretation_tr=(
                    "Gelecek dönemlerde daha fazla veri eklendikçe değişim izlenebilir."
                ),
            )
        )

    return insights


async def default_risk_handler(state: AnalysisState) -> list[RiskFlag]:
    """Produce deterministic, evidence-backed risk flags strictly from Finance Engine metrics."""
    metrics = state.metrics
    if metrics is None:
        return []

    risks: list[RiskFlag] = []
    if metrics.net_cashflow_minor < 0:
        risks.append(
            RiskFlag(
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

    if metrics.debt_burden.risk_band in ("elevated", "high", "no_income_baseline"):
        severity = "high" if metrics.debt_burden.risk_band != "elevated" else "medium"
        risks.append(
            RiskFlag(
                id="risk_debt_burden",
                severity=severity,
                title_tr="Yüksek borç ödeme yükü",
                reason_tr=(
                    f"Borç risk bandı '{metrics.debt_burden.risk_band}' "
                    f"(toplam borç ödemesi: {metrics.debt_burden.total_debt_payment_minor} minor)."
                ),
                evidence_metric_id="debt_burden.risk_band",
            )
        )

    for budget in metrics.budgets:
        if budget.status == "over_budget":
            risks.append(
                RiskFlag(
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

    return risks


async def default_savings_handler(state: AnalysisState) -> list[SavingsRecommendation]:
    """Safe no-hallucination default before FAZ 9 Savings Coach Agent is attached."""
    _ = state
    return []


async def default_critic_handler(state: AnalysisState) -> tuple[CriticDecision, list[str]]:
    """Deterministic structural critic verifying metrics presence and clarification status."""
    issues: list[str] = []
    if state.metrics is None:
        issues.append("Finance Engine metrikleri bulunamadı.")
        return "needs_revision", issues
    if state.needs_user_clarification:
        issues.append("Kullanıcıdan netleştirme bekleyen alanlar mevcut.")
        return "needs_user_clarification", issues
    return "approved", []


def build_finance_engine_inputs(
    state: AnalysisState,
) -> tuple[list[FinanceTransactionInput], list[SavingsGoalInput]]:
    """Convert extracted/categorized items into deterministic Finance Engine input models."""
    active_map = build_active_category_map(state.available_categories or None)
    categorized_by_index = {item.item_index: item for item in state.categorized_items}
    fallback_date = state.period_start or state.reference_date or datetime.now(UTC).date()
    fallback_dt = datetime.combine(fallback_date, dt_time(12, 0), tzinfo=UTC)

    txs: list[FinanceTransactionInput] = []
    goals: list[SavingsGoalInput] = [g.model_copy() for g in state.existing_goals]

    for idx, item in enumerate(state.extracted_items):
        if item.amount_minor is None:
            continue
        if item.kind == "saving_goal":
            goals.append(
                SavingsGoalInput(
                    id=f"extracted-goal-{idx}",
                    title=item.description[:150],
                    target_minor=item.amount_minor,
                    current_minor=0,
                    currency=item.currency or state.currency,
                    target_date=item.target_date,
                )
            )
            continue

        tx_type: TransactionType = item.kind
        cat = categorized_by_index.get(idx)
        cat_slug = cat.category_slug if cat is not None else "other"
        cat_entry = active_map.get(cat_slug, active_map["other"])
        occurred_at = (
            datetime.combine(item.occurred_date, dt_time(12, 0), tzinfo=UTC)
            if item.occurred_date is not None
            else fallback_dt
        )
        txs.append(
            FinanceTransactionInput(
                id=f"extracted-tx-{idx}",
                type=tx_type,
                amount_minor=item.amount_minor,
                currency=item.currency or state.currency,
                category_slug=cat_entry.slug,
                category_name=cat_entry.name_tr,
                occurred_at=occurred_at,
                is_essential=cat_entry.is_essential,
                is_approximate=item.is_approximate,
            )
        )

    return txs, goals


def _merge_redacted_pii(existing: list[str], added: list[str]) -> list[str]:
    merged = list(existing)
    for item in added:
        if item not in merged:
            merged.append(item)
    return merged


def _build_trace_update(
    state: AnalysisState,
    entry: AgentTraceEntry,
) -> dict[str, Any]:
    return {
        "trace": [*state.trace, entry],
        "total_latency_ms": state.total_latency_ms + entry.latency_ms,
        "total_tokens": state.total_tokens + entry.usage.total_tokens,
        "total_estimated_cost_usd": state.total_estimated_cost_usd + entry.estimated_cost_usd,
    }


class WorkflowNodes:
    """Collection of isolated, unit-testable async nodes for the LangGraph pipeline."""

    def __init__(
        self,
        *,
        extraction_agent: ExtractionAgent,
        categorization_agent: CategorizationAgent,
        analysis_handler: AnalysisNodeHandler = default_analysis_handler,
        risk_handler: RiskNodeHandler = default_risk_handler,
        savings_handler: SavingsNodeHandler = default_savings_handler,
        critic_handler: CriticNodeHandler = default_critic_handler,
        node_max_retries: int = 1,
        sleep_fn: SleepFn = asyncio.sleep,
    ) -> None:
        if node_max_retries < 0 or node_max_retries > 3:
            raise ValueError("node_max_retries 0 ile 3 arasında olmalıdır.")
        self._extraction_agent = extraction_agent
        self._categorization_agent = categorization_agent
        self._analysis_handler = analysis_handler
        self._risk_handler = risk_handler
        self._savings_handler = savings_handler
        self._critic_handler = critic_handler
        self._node_max_retries = node_max_retries
        self._sleep_fn = sleep_fn

    def _record_node_failure(
        self,
        state: AnalysisState,
        *,
        node_name: str,
        exc: Exception,
        started_at: datetime,
        started_perf: float,
        attempts: int,
    ) -> dict[str, Any]:
        completed_at = datetime.now(UTC)
        latency_ms = max(0, int((time.perf_counter() - started_perf) * 1000))
        if isinstance(exc, LLMError):
            code = exc.code
            message = sanitize_error_message(exc.safe_message)
            retryable = exc.retryable
        else:
            code = "NODE_EXECUTION_ERROR"
            message = sanitize_error_message(f"{node_name} adımı beklenmeyen bir hatayla durdu.")
            retryable = False

        err = AgentError(
            node=node_name,
            code=code,
            message=message,
            retryable=retryable,
            occurred_at=completed_at,
        )
        trace_entry = AgentTraceEntry(
            node_name=node_name,
            status="failed",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=attempts,
            error_code=code,
        )
        logger.error(
            "workflow_node_failed job_id=%s node=%s code=%s attempts=%d latency_ms=%d",
            state.job_id,
            node_name,
            code,
            attempts,
            latency_ms,
        )
        update = _build_trace_update(state, trace_entry)
        update.update(
            {
                "status": "failed",
                "failed_node": node_name,
                "errors": [*state.errors, err],
            }
        )
        return update

    async def _run_with_retry[T](
        self,
        fn: Callable[[], Awaitable[T]],
    ) -> tuple[T, int]:
        attempts = 0
        while True:
            attempts += 1
            try:
                result = await fn()
                return result, attempts
            except LLMError as exc:
                if exc.retryable and attempts <= self._node_max_retries:
                    await self._sleep_fn(min(0.25 * (2 ** (attempts - 1)), 2.0))
                    continue
                raise

    async def extraction_node(self, state: AnalysisState) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        started_perf = time.perf_counter()
        attempts = 1
        try:
            payload = ExtractionInput(
                raw_text=state.raw_text,
                default_currency=state.currency,
                user_timezone=state.user_timezone,
                period_start=state.period_start,
                period_end=state.period_end,
                clarification_answers=state.clarification_answers,
            )
            result, attempts = await self._run_with_retry(
                lambda: self._extraction_agent.run(payload)
            )
        except Exception as exc:
            return self._record_node_failure(
                state,
                node_name="extraction",
                exc=exc,
                started_at=started_at,
                started_perf=started_perf,
                attempts=attempts,
            )

        completed_at = datetime.now(UTC)
        latency_ms = max(
            result.telemetry.latency_ms,
            int((time.perf_counter() - started_perf) * 1000),
        )
        trace_entry = AgentTraceEntry(
            node_name="extraction",
            status="short_circuited" if result.short_circuited else "ok",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=attempts,
            provider=result.telemetry.provider,
            model_id=result.telemetry.model_id,
            input_hash=result.telemetry.input_hash,
            usage=result.telemetry.usage,
            estimated_cost_usd=result.telemetry.estimated_cost_usd,
        )
        update = _build_trace_update(state, trace_entry)
        update.update(
            {
                "extracted_items": result.output.items,
                "clarifications": result.output.clarifications,
                "needs_user_clarification": result.output.needs_user_clarification,
                "prompt_injection_detected": (
                    state.prompt_injection_detected or result.prompt_injection_detected
                ),
                "redacted_pii_types": _merge_redacted_pii(
                    state.redacted_pii_types,
                    result.redacted_pii_types,
                ),
            }
        )
        return update

    async def clarification_pause_node(self, state: AnalysisState) -> dict[str, Any]:
        now = datetime.now(UTC)
        trace_entry = AgentTraceEntry(
            node_name="clarification_pause",
            status="paused",
            started_at=now,
            completed_at=now,
            latency_ms=0,
            attempt=1,
        )
        update = _build_trace_update(state, trace_entry)
        update.update(
            {
                "status": "needs_input",
                "needs_user_clarification": True,
            }
        )
        return update

    async def categorization_node(self, state: AnalysisState) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        started_perf = time.perf_counter()
        attempts = 1
        try:
            items = [
                CategorizationItemInput(
                    item_index=idx,
                    kind=item.kind,
                    description=item.description,
                    amount_minor=item.amount_minor,
                    currency=item.currency,
                    suggested_category_slug=item.suggested_category_slug,
                )
                for idx, item in enumerate(state.extracted_items)
            ]
            payload = CategorizationInput(
                user_id=state.user_id,
                items=items,
                available_categories=state.available_categories,
            )
            result, attempts = await self._run_with_retry(
                lambda: self._categorization_agent.run(payload)
            )
        except Exception as exc:
            return self._record_node_failure(
                state,
                node_name="categorization",
                exc=exc,
                started_at=started_at,
                started_perf=started_perf,
                attempts=attempts,
            )

        completed_at = datetime.now(UTC)
        latency_ms = max(
            result.telemetry.latency_ms,
            int((time.perf_counter() - started_perf) * 1000),
        )
        trace_entry = AgentTraceEntry(
            node_name="categorization",
            status="short_circuited" if result.short_circuited else "ok",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=attempts,
            provider=result.telemetry.provider,
            model_id=result.telemetry.model_id,
            input_hash=result.telemetry.input_hash,
            usage=result.telemetry.usage,
            estimated_cost_usd=result.telemetry.estimated_cost_usd,
        )
        update = _build_trace_update(state, trace_entry)
        update.update(
            {
                "categorized_items": result.output.items,
                "needs_category_review": result.output.needs_user_review,
                "redacted_pii_types": _merge_redacted_pii(
                    state.redacted_pii_types,
                    result.redacted_pii_types,
                ),
            }
        )
        return update

    async def finance_engine_node(self, state: AnalysisState) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        started_perf = time.perf_counter()
        try:
            txs, goals = build_finance_engine_inputs(state)
            metrics = compute_finance_metrics(
                txs,
                currency=state.currency,
                budgets=state.existing_budgets,
                goals=goals,
                previous_transactions=state.previous_period_transactions,
                period_start=state.period_start,
                period_end=state.period_end,
                reference_date=state.reference_date,
            )
        except Exception as exc:
            return self._record_node_failure(
                state,
                node_name="finance_engine",
                exc=exc,
                started_at=started_at,
                started_perf=started_perf,
                attempts=1,
            )

        completed_at = datetime.now(UTC)
        latency_ms = max(0, int((time.perf_counter() - started_perf) * 1000))
        trace_entry = AgentTraceEntry(
            node_name="finance_engine",
            status="ok",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=1,
        )
        update = _build_trace_update(state, trace_entry)
        update["metrics"] = metrics
        return update

    async def analysis_node(self, state: AnalysisState) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        started_perf = time.perf_counter()
        attempts = 1
        try:
            insights, attempts = await self._run_with_retry(lambda: self._analysis_handler(state))
        except Exception as exc:
            return self._record_node_failure(
                state,
                node_name="analysis",
                exc=exc,
                started_at=started_at,
                started_perf=started_perf,
                attempts=attempts,
            )

        completed_at = datetime.now(UTC)
        latency_ms = max(0, int((time.perf_counter() - started_perf) * 1000))
        trace_entry = AgentTraceEntry(
            node_name="analysis",
            status="ok",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=attempts,
        )
        update = _build_trace_update(state, trace_entry)
        update["insights"] = insights
        return update

    async def risk_node(self, state: AnalysisState) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        started_perf = time.perf_counter()
        attempts = 1
        try:
            risks, attempts = await self._run_with_retry(lambda: self._risk_handler(state))
        except Exception as exc:
            return self._record_node_failure(
                state,
                node_name="risk",
                exc=exc,
                started_at=started_at,
                started_perf=started_perf,
                attempts=attempts,
            )

        completed_at = datetime.now(UTC)
        latency_ms = max(0, int((time.perf_counter() - started_perf) * 1000))
        trace_entry = AgentTraceEntry(
            node_name="risk",
            status="ok",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=attempts,
        )
        update = _build_trace_update(state, trace_entry)
        update["risks"] = risks
        return update

    async def savings_node(self, state: AnalysisState) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        started_perf = time.perf_counter()
        attempts = 1
        try:
            recommendations, attempts = await self._run_with_retry(
                lambda: self._savings_handler(state)
            )
        except Exception as exc:
            return self._record_node_failure(
                state,
                node_name="savings",
                exc=exc,
                started_at=started_at,
                started_perf=started_perf,
                attempts=attempts,
            )

        completed_at = datetime.now(UTC)
        latency_ms = max(0, int((time.perf_counter() - started_perf) * 1000))
        trace_entry = AgentTraceEntry(
            node_name="savings",
            status="ok",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=attempts,
        )
        update = _build_trace_update(state, trace_entry)
        update["recommendations"] = recommendations
        return update

    async def critic_node(self, state: AnalysisState) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        started_perf = time.perf_counter()
        attempts = 1
        try:
            (decision, issues), attempts = await self._run_with_retry(
                lambda: self._critic_handler(state)
            )
        except Exception as exc:
            return self._record_node_failure(
                state,
                node_name="critic",
                exc=exc,
                started_at=started_at,
                started_perf=started_perf,
                attempts=attempts,
            )

        needs_review = state.needs_user_review or state.needs_category_review
        if decision == "needs_revision" and state.revision_count >= state.max_revisions:
            decision = "needs_review"
            needs_review = True
        elif decision == "needs_review":
            needs_review = True

        completed_at = datetime.now(UTC)
        latency_ms = max(0, int((time.perf_counter() - started_perf) * 1000))
        trace_entry = AgentTraceEntry(
            node_name="critic",
            status="ok",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=attempts,
        )
        update = _build_trace_update(state, trace_entry)
        update.update(
            {
                "critic_status": decision,
                "critic_issues": issues,
                "needs_user_review": needs_review,
            }
        )
        return update

    async def revision_node(self, state: AnalysisState) -> dict[str, Any]:
        now = datetime.now(UTC)
        trace_entry = AgentTraceEntry(
            node_name="revision",
            status="ok",
            started_at=now,
            completed_at=now,
            latency_ms=0,
            attempt=state.revision_count + 1,
        )
        update = _build_trace_update(state, trace_entry)
        update["revision_count"] = state.revision_count + 1
        return update

    async def report_node(self, state: AnalysisState) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        started_perf = time.perf_counter()
        if state.metrics is None:
            return self._record_node_failure(
                state,
                node_name="report",
                exc=ValueError("Rapor üretmek için Finance Engine metrikleri zorunludur."),
                started_at=started_at,
                started_perf=started_perf,
                attempts=1,
            )

        metrics = state.metrics
        summary = (
            f"Dönemde {metrics.total_income_minor} minor gelir, "
            f"{metrics.total_expense_minor} minor gider, "
            f"{metrics.total_debt_payment_minor} minor borç ödemesi ve "
            f"{metrics.total_saving_minor} minor tasarruf hesaplandı. "
            f"Net nakit akışı: {metrics.net_cashflow_minor} minor ({metrics.currency})."
        )
        report = ReportDraft(
            title_tr="Finansal Analiz Özeti",
            currency=metrics.currency,
            period_start=metrics.period_start,
            period_end=metrics.period_end,
            summary_tr=summary,
            total_income_minor=metrics.total_income_minor,
            total_expense_minor=metrics.total_expense_minor,
            total_debt_payment_minor=metrics.total_debt_payment_minor,
            total_saving_minor=metrics.total_saving_minor,
            net_cashflow_minor=metrics.net_cashflow_minor,
            insight_count=len(state.insights),
            risk_count=len(state.risks),
            recommendation_count=len(state.recommendations),
            needs_user_review=state.needs_user_review,
            disclaimer=STANDARD_DISCLAIMER_TR,
        )
        completed_at = datetime.now(UTC)
        latency_ms = max(0, int((time.perf_counter() - started_perf) * 1000))
        trace_entry = AgentTraceEntry(
            node_name="report",
            status="ok",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency_ms,
            attempt=1,
            usage=TokenUsage(),
        )
        update = _build_trace_update(state, trace_entry)
        update.update(
            {
                "report": report,
                "status": "completed",
                "completed_at": completed_at,
            }
        )
        return update

    async def failure_node(self, state: AnalysisState) -> dict[str, Any]:
        """Terminal failure node preserving all prior partial state for diagnostics."""
        now = datetime.now(UTC)
        trace_entry = AgentTraceEntry(
            node_name="failure",
            status="failed",
            started_at=now,
            completed_at=now,
            latency_ms=0,
            attempt=1,
            error_code=state.errors[-1].code if state.errors else "WORKFLOW_FAILED",
        )
        update = _build_trace_update(state, trace_entry)
        update.update(
            {
                "status": "failed",
                "completed_at": now,
            }
        )
        return update


def build_full_workflow_nodes(
    provider: LLMProvider,
    *,
    override_store: CategoryOverrideStore | None = None,
    confidence_threshold: Decimal = DEFAULT_CATEGORIZATION_CONFIDENCE_THRESHOLD,
    node_max_retries: int = 1,
    sleep_fn: SleepFn = asyncio.sleep,
) -> WorkflowNodes:
    """Wire all FAZ 6-9 specialist agents behind the provider-agnostic WorkflowNodes."""
    extraction_agent = ExtractionAgent(provider)
    categorization_agent = CategorizationAgent(
        provider,
        override_store=override_store,
        confidence_threshold=confidence_threshold,
    )
    analysis_agent = FinancialAnalysisAgent(provider)
    risk_agent = RiskAnomalyAgent(provider)
    savings_agent = SavingsCoachAgent(provider)
    critic_agent = CriticAgent(provider)

    async def _analysis(state: AnalysisState) -> list[AnalysisInsight]:
        if state.metrics is None:
            return []
        result = await analysis_agent.run(state.metrics)
        return [AnalysisInsight(**item.model_dump()) for item in result.insights]

    async def _risk(state: AnalysisState) -> list[RiskFlag]:
        if state.metrics is None:
            return []
        dup_count = sum(1 for item in state.extracted_items if item.duplicate_candidate)
        result = await risk_agent.run(state.metrics, duplicate_count=dup_count)
        return [RiskFlag(**item.model_dump()) for item in result.risks]

    async def _savings(state: AnalysisState) -> list[SavingsRecommendation]:
        if state.metrics is None:
            return []
        result = await savings_agent.run(state.metrics)
        return [SavingsRecommendation(**item.model_dump()) for item in result.recommendations]

    async def _critic(state: AnalysisState) -> tuple[CriticDecision, list[str]]:
        result = await critic_agent.run(
            metrics=state.metrics,
            needs_user_clarification=state.needs_user_clarification,
            insights=[i.model_dump(mode="json") for i in state.insights],
            risks=[r.model_dump(mode="json") for r in state.risks],
            recommendations=[rec.model_dump(mode="json") for rec in state.recommendations],
        )
        return result.decision, result.issues

    return WorkflowNodes(
        extraction_agent=extraction_agent,
        categorization_agent=categorization_agent,
        analysis_handler=_analysis,
        risk_handler=_risk,
        savings_handler=_savings,
        critic_handler=_critic,
        node_max_retries=node_max_retries,
        sleep_fn=sleep_fn,
    )
