"""Strict Pydantic v2 models for the deterministic Finance Engine (FAZ 4).

All monetary values are integer minor units (`int`, e.g. kuruş for TRY).
All ratios and percentages are `decimal.Decimal` — binary `float` is forbidden.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.finance import MAX_MINOR_AMOUNT, TransactionType

BudgetStatus = Literal["within_budget", "near_limit", "over_budget"]
DebtRiskBand = Literal["none", "healthy", "moderate", "elevated", "high", "no_income_baseline"]


class FinanceTransactionInput(BaseModel):
    """Normalized transaction record passed into the Finance Engine."""

    id: str | None = None
    type: TransactionType
    amount_minor: int = Field(gt=0, le=MAX_MINOR_AMOUNT)
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    category_slug: str = Field(default="other", min_length=1)
    category_name: str = Field(default="Diğer", min_length=1)
    occurred_at: datetime
    is_essential: bool = False
    is_approximate: bool = False

    @field_validator("occurred_at")
    @classmethod
    def require_tz_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must include timezone info.")
        return value


class BudgetInput(BaseModel):
    """Budget limit definition for variance calculation."""

    id: str | None = None
    category_slug: str | None = None
    category_name: str = "Genel Bütçe"
    limit_minor: int = Field(gt=0, le=MAX_MINOR_AMOUNT)
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    period_start: date
    period_end: date

    @model_validator(mode="after")
    def validate_period(self) -> "BudgetInput":
        if self.period_end < self.period_start:
            raise ValueError("period_end cannot be before period_start.")
        return self


class SavingsGoalInput(BaseModel):
    """Savings goal record for progress and monthly requirement math."""

    id: str | None = None
    title: str = Field(min_length=1, max_length=150)
    target_minor: int = Field(gt=0, le=MAX_MINOR_AMOUNT)
    current_minor: int = Field(default=0, ge=0, le=MAX_MINOR_AMOUNT)
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    target_date: date | None = None


class CategoryBreakdown(BaseModel):
    """Aggregated outflow metrics for a single category."""

    category_slug: str
    category_name: str
    is_essential: bool
    total_minor: int
    transaction_count: int
    share_of_outflow_pct: Decimal
    share_of_expense_pct: Decimal


class BudgetVariance(BaseModel):
    """Actual spending compared against a budget limit."""

    budget_id: str | None = None
    category_slug: str | None = None
    category_name: str
    limit_minor: int
    actual_minor: int
    remaining_minor: int
    variance_minor: int
    utilization_pct: Decimal
    status: BudgetStatus


class GoalProgress(BaseModel):
    """Progress calculation toward a user-defined savings goal."""

    goal_id: str | None = None
    title: str
    target_minor: int
    current_minor: int
    remaining_minor: int
    completion_pct: Decimal
    months_remaining: int | None
    required_monthly_saving_minor: int | None
    is_achievable_with_net_cashflow: bool | None
    status_note: str


class DebtBurdenMetrics(BaseModel):
    """Debt payment burden relative to total income."""

    total_debt_payment_minor: int
    debt_to_income_pct: Decimal | None
    risk_band: DebtRiskBand


class CategoryPeriodDelta(BaseModel):
    """Category-level change between current and previous periods."""

    category_slug: str
    category_name: str
    current_minor: int
    previous_minor: int
    delta_minor: int
    delta_pct: Decimal | None


class PeriodComparison(BaseModel):
    """Comparison against a prior period.

    When `has_previous_period` is False, all deltas are None so downstream LLM
    agents never hallucinate trends from missing historical data.
    """

    has_previous_period: bool
    previous_period_start: date | None = None
    previous_period_end: date | None = None
    income_delta_minor: int | None = None
    income_delta_pct: Decimal | None = None
    expense_delta_minor: int | None = None
    expense_delta_pct: Decimal | None = None
    net_cashflow_delta_minor: int | None = None
    category_deltas: list[CategoryPeriodDelta] = Field(default_factory=list)


class FinanceMetrics(BaseModel):
    """Complete deterministic financial snapshot consumed by AI agents and UI."""

    currency: str
    period_start: date | None = None
    period_end: date | None = None
    transaction_count: int
    approximate_count: int
    excluded_other_currency_count: int
    total_income_minor: int
    total_expense_minor: int
    total_debt_payment_minor: int
    total_saving_minor: int
    total_outflow_minor: int
    net_cashflow_minor: int
    discretionary_net_minor: int
    essential_expense_minor: int
    non_essential_expense_minor: int
    savings_rate_pct: Decimal | None
    explicit_saving_rate_pct: Decimal | None
    categories: list[CategoryBreakdown] = Field(default_factory=list)
    budgets: list[BudgetVariance] = Field(default_factory=list)
    goals: list[GoalProgress] = Field(default_factory=list)
    debt_burden: DebtBurdenMetrics
    comparison: PeriodComparison
