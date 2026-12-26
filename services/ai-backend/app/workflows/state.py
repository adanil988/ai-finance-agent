"""Typed Pydantic v2 AnalysisState and workflow artifact contracts (FAZ 8).

All monetary values use integer minor units (`int`); all ratios, confidence scores,
and costs use `decimal.Decimal`. Binary `float` is intentionally forbidden.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.agents.categorization import CategorizedItem
from app.agents.extraction import ClarificationQuestion, ExtractedItem
from app.finance.categories import CategoryDictionaryEntry
from app.finance.models import (
    BudgetInput,
    FinanceMetrics,
    FinanceTransactionInput,
    SavingsGoalInput,
)
from app.llm.types import TokenUsage

AnalysisStatus = Literal["queued", "running", "needs_input", "completed", "failed", "cancelled"]
InputType = Literal["free_text", "csv", "manual"]
RiskSeverity = Literal["info", "low", "medium", "high"]
CriticDecision = Literal["approved", "needs_revision", "needs_user_clarification", "needs_review"]
TraceNodeStatus = Literal["ok", "short_circuited", "paused", "failed"]
RecommendationPriority = Literal["low", "medium", "high"]
RecommendationDifficulty = Literal["easy", "moderate", "hard"]
RecommendationDecision = Literal["pending", "accepted", "rejected", "deferred"]

STANDARD_DISCLAIMER_TR = (
    "Bu çıktı finansal farkındalık ve eğitim amaçlıdır; profesyonel finansal danışmanlık değildir."
)


class AnalysisInsight(BaseModel):
    """Structured financial observation grounded in Finance Engine metrics."""

    id: str = Field(min_length=1, max_length=64)
    metric_id: str = Field(min_length=1, max_length=120)
    observation_tr: str = Field(min_length=1, max_length=500)
    interpretation_tr: str = Field(min_length=1, max_length=500)


class RiskFlag(BaseModel):
    """Evidence-backed risk or anomaly finding."""

    id: str = Field(min_length=1, max_length=64)
    severity: RiskSeverity
    title_tr: str = Field(min_length=1, max_length=160)
    reason_tr: str = Field(min_length=1, max_length=500)
    evidence_metric_id: str = Field(min_length=1, max_length=120)


class SavingsRecommendation(BaseModel):
    """Actionable, non-judgmental savings recommendation awaiting user decision."""

    id: str = Field(min_length=1, max_length=64)
    title_tr: str = Field(min_length=1, max_length=160)
    rationale_tr: str = Field(min_length=1, max_length=500)
    action_tr: str = Field(min_length=1, max_length=500)
    priority: RecommendationPriority
    difficulty: RecommendationDifficulty
    estimated_monthly_impact_minor: int | None = Field(default=None, ge=0)
    target_goal_title: str | None = Field(default=None, max_length=150)
    user_decision: RecommendationDecision = "pending"


class AgentError(BaseModel):
    """Sanitized node failure record (never contains API keys or raw user text)."""

    node: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=500)
    retryable: bool = False
    occurred_at: datetime


class AgentTraceEntry(BaseModel):
    """Privacy-safe execution trace for a single workflow node."""

    node_name: str = Field(min_length=1, max_length=64)
    status: TraceNodeStatus
    started_at: datetime
    completed_at: datetime
    latency_ms: int = Field(ge=0)
    attempt: int = Field(default=1, ge=0)
    provider: str = "deterministic"
    model_id: str = "deterministic"
    input_hash: str | None = Field(default=None, min_length=64, max_length=64)
    usage: TokenUsage = Field(default_factory=TokenUsage)
    estimated_cost_usd: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    error_code: str | None = None


class ReportDraft(BaseModel):
    """Deterministic report summary assembled from verified Finance Engine outputs."""

    title_tr: str = Field(min_length=1, max_length=160)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    period_start: date | None = None
    period_end: date | None = None
    ai_generated_label_tr: str = (
        "AI destekli özet — doğrulanmış Finance Engine verileriyle üretildi"
    )
    summary_tr: str = Field(min_length=1, max_length=1000)
    total_income_minor: int
    total_expense_minor: int
    total_debt_payment_minor: int
    total_saving_minor: int
    net_cashflow_minor: int
    insight_count: int = Field(ge=0)
    risk_count: int = Field(ge=0)
    recommendation_count: int = Field(ge=0)
    needs_user_review: bool = False
    disclaimer: str = STANDARD_DISCLAIMER_TR


class AnalysisState(BaseModel):
    """Shared typed state carried across every LangGraph workflow node."""

    job_id: UUID
    user_id: UUID
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    input_type: InputType = "free_text"
    period_start: date | None = None
    period_end: date | None = None
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    user_timezone: str = Field(default="Europe/Istanbul", min_length=1, max_length=64)
    reference_date: date | None = None

    # Transient user/context inputs (raw_text is NEVER logged or written to trace).
    raw_text: str = Field(default="", max_length=12_000)
    clarification_answers: dict[str, str] = Field(default_factory=dict)
    available_categories: list[CategoryDictionaryEntry] = Field(default_factory=list)
    existing_budgets: list[BudgetInput] = Field(default_factory=list)
    existing_goals: list[SavingsGoalInput] = Field(default_factory=list)
    previous_period_transactions: list[FinanceTransactionInput] = Field(default_factory=list)

    # Pipeline outputs
    extracted_items: list[ExtractedItem] = Field(default_factory=list)
    clarifications: list[ClarificationQuestion] = Field(default_factory=list)
    needs_user_clarification: bool = False
    prompt_injection_detected: bool = False
    categorized_items: list[CategorizedItem] = Field(default_factory=list)
    needs_category_review: bool = False
    metrics: FinanceMetrics | None = None
    insights: list[AnalysisInsight] = Field(default_factory=list)
    risks: list[RiskFlag] = Field(default_factory=list)
    recommendations: list[SavingsRecommendation] = Field(default_factory=list)
    critic_status: CriticDecision | None = None
    critic_issues: list[str] = Field(default_factory=list)
    revision_count: int = Field(default=0, ge=0)
    max_revisions: int = Field(default=1, ge=0, le=2)
    needs_user_review: bool = False
    report: ReportDraft | None = None

    # Lifecycle & observability
    status: AnalysisStatus = "queued"
    failed_node: str | None = None
    errors: list[AgentError] = Field(default_factory=list)
    trace: list[AgentTraceEntry] = Field(default_factory=list)
    redacted_pii_types: list[str] = Field(default_factory=list)
    total_latency_ms: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    total_estimated_cost_usd: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    started_at: datetime | None = None
    completed_at: datetime | None = None
