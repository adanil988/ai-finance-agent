"""Comprehensive unit tests for the deterministic Decimal Finance Engine (FAZ 4)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from app.finance import (
    BudgetInput,
    FinanceTransactionInput,
    SavingsGoalInput,
    calculate_debt_burden,
    ceil_div_minor,
    compute_finance_metrics,
    to_percent,
)
from app.schemas.finance import TransactionType


def _assert_no_floats(obj: Any) -> None:
    assert not isinstance(obj, float), f"Binary float detected in finance output: {obj!r}"
    if isinstance(obj, dict):
        for value in obj.values():
            _assert_no_floats(value)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_floats(item)


def _tx(
    tx_type: TransactionType,
    amount_minor: int,
    *,
    slug: str = "other",
    name: str = "Diğer",
    currency: str = "TRY",
    day: int = 10,
    month: int = 12,
    year: int = 2026,
    is_essential: bool = False,
    is_approximate: bool = False,
) -> FinanceTransactionInput:
    return FinanceTransactionInput(
        type=tx_type,
        amount_minor=amount_minor,
        currency=currency,
        category_slug=slug,
        category_name=name,
        occurred_at=datetime(year, month, day, 12, 0, tzinfo=UTC),
        is_essential=is_essential,
        is_approximate=is_approximate,
    )


def test_spec_section_1_2_turkish_scenario_exact_math() -> None:
    txs = [
        _tx("income", 5_200_000, slug="salary_income", name="Maaş / Düzenli Gelir", day=1),
        _tx("expense", 1_500_000, slug="housing", name="Konut / Kira", day=2, is_essential=True),
        _tx("expense", 650_000, slug="groceries", name="Market / Gıda", day=5, is_essential=True),
        _tx("expense", 200_000, slug="transportation", name="Ulaşım", day=8, is_essential=True),
        _tx("expense", 300_000, slug="dining_out", name="Restoran / Dışarıda Yemek", day=10),
        _tx(
            "debt_payment",
            500_000,
            slug="debt_payment",
            name="Borç / Kredi Ödemesi",
            day=15,
            is_essential=True,
        ),
        _tx("expense", 45_000, slug="subscriptions", name="Abonelikler", day=18),
    ]
    budgets = [
        BudgetInput(
            id="b-overall",
            category_slug=None,
            category_name="Genel Bütçe",
            limit_minor=3_500_000,
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 31),
        ),
        BudgetInput(
            id="b-groceries",
            category_slug="groceries",
            category_name="Market / Gıda",
            limit_minor=600_000,
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 31),
        ),
    ]
    goals = [
        SavingsGoalInput(
            id="g-1",
            title="3 Aylık Birikim",
            target_minor=2_000_000,
            current_minor=0,
            target_date=date(2027, 3, 1),
        )
    ]

    metrics = compute_finance_metrics(
        txs,
        currency="TRY",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        budgets=budgets,
        goals=goals,
        reference_date=date(2026, 12, 1),
    )

    _assert_no_floats(metrics.model_dump())

    assert metrics.total_income_minor == 5_200_000
    assert metrics.total_expense_minor == 2_695_000
    assert metrics.total_debt_payment_minor == 500_000
    assert metrics.total_outflow_minor == 3_195_000
    assert metrics.net_cashflow_minor == 2_005_000
    assert metrics.essential_expense_minor == 2_350_000
    assert metrics.non_essential_expense_minor == 345_000
    assert metrics.savings_rate_pct == Decimal("38.56")
    assert metrics.debt_burden.debt_to_income_pct == Decimal("9.62")
    assert metrics.debt_burden.risk_band == "healthy"
    assert metrics.categories[0].category_slug == "housing"

    # Budgets
    overall = next(b for b in metrics.budgets if b.budget_id == "b-overall")
    assert overall.actual_minor == 3_195_000
    assert overall.utilization_pct == Decimal("91.29")
    assert overall.status == "near_limit"

    groceries = next(b for b in metrics.budgets if b.budget_id == "b-groceries")
    assert groceries.status == "over_budget"
    assert groceries.variance_minor == 50_000

    # Goal (20.000 TL / 3 months -> ceil = 666_667 kuruş)
    goal = metrics.goals[0]
    assert goal.months_remaining == 3
    assert goal.required_monthly_saving_minor == 666_667
    assert goal.is_achievable_with_net_cashflow is True

    # Missing previous period -> no hallucinated trends
    assert metrics.comparison.has_previous_period is False
    assert metrics.comparison.expense_delta_minor is None
    assert metrics.comparison.category_deltas == []


def test_empty_period_is_zero_division_safe() -> None:
    metrics = compute_finance_metrics([], currency="TRY")
    _assert_no_floats(metrics.model_dump())

    assert metrics.transaction_count == 0
    assert metrics.total_income_minor == 0
    assert metrics.total_expense_minor == 0
    assert metrics.net_cashflow_minor == 0
    assert metrics.savings_rate_pct is None
    assert metrics.debt_burden.risk_band == "none"
    assert metrics.debt_burden.debt_to_income_pct is None
    assert metrics.categories == []


def test_zero_income_with_debt_returns_no_income_baseline() -> None:
    txs = [
        _tx("expense", 100_000, slug="groceries", name="Market / Gıda"),
        _tx("debt_payment", 250_000, slug="debt_payment", name="Borç"),
    ]
    metrics = compute_finance_metrics(txs, currency="TRY")
    assert metrics.net_cashflow_minor == -350_000
    assert metrics.savings_rate_pct is None
    assert metrics.debt_burden.debt_to_income_pct is None
    assert metrics.debt_burden.risk_band == "no_income_baseline"


def test_decimal_rounding_and_mixed_currency_isolation() -> None:
    txs = [
        _tx("expense", 10, slug="a", name="A", currency="TRY"),
        _tx("expense", 20, slug="b", name="B", currency="TRY"),
        _tx("income", 500_000, slug="salary", name="USD Maaş", currency="USD"),
    ]
    metrics = compute_finance_metrics(txs, currency="TRY")
    _assert_no_floats(metrics.model_dump())

    assert metrics.total_income_minor == 0
    assert metrics.total_expense_minor == 30
    assert metrics.excluded_other_currency_count == 1
    assert to_percent(1, 3) == Decimal("33.33")
    assert to_percent(2, 3) == Decimal("66.67")
    assert ceil_div_minor(2_000_000, 3) == 666_667


@pytest.mark.parametrize(
    ("debt", "income", "expected_band"),
    [
        (0, 1_000_000, "none"),
        (199_900, 1_000_000, "healthy"),
        (200_000, 1_000_000, "moderate"),
        (350_000, 1_000_000, "elevated"),
        (500_000, 1_000_000, "high"),
        (100_000, 0, "no_income_baseline"),
    ],
)
def test_debt_burden_risk_bands(debt: int, income: int, expected_band: str) -> None:
    assert calculate_debt_burden(debt, income).risk_band == expected_band


def test_goal_progress_edge_cases() -> None:
    goals = [
        SavingsGoalInput(
            id="reached",
            title="Tamamlandı",
            target_minor=100_000,
            current_minor=120_000,
            target_date=date(2027, 5, 1),
        ),
        SavingsGoalInput(
            id="no-date",
            title="Tarihsiz",
            target_minor=500_000,
            current_minor=100_000,
            target_date=None,
        ),
        SavingsGoalInput(
            id="past",
            title="Geçmiş",
            target_minor=500_000,
            current_minor=200_000,
            target_date=date(2026, 11, 1),
        ),
    ]
    metrics = compute_finance_metrics(
        [_tx("income", 100_000, slug="salary", name="Maaş")],
        goals=goals,
        reference_date=date(2026, 12, 15),
    )
    by_id = {g.goal_id: g for g in metrics.goals}
    assert by_id["reached"].remaining_minor == 0
    assert by_id["reached"].is_achievable_with_net_cashflow is True
    assert by_id["no-date"].required_monthly_saving_minor is None
    assert by_id["no-date"].is_achievable_with_net_cashflow is None
    assert by_id["past"].months_remaining == 0
    assert by_id["past"].required_monthly_saving_minor == 300_000
    assert by_id["past"].is_achievable_with_net_cashflow is False


def test_period_comparison_with_previous_data() -> None:
    prev = [
        _tx("income", 5_000_000, slug="salary_income", name="Maaş", month=11),
        _tx("expense", 500_000, slug="groceries", name="Market / Gıda", month=11),
    ]
    curr = [
        _tx("income", 5_500_000, slug="salary_income", name="Maaş", month=12),
        _tx("expense", 600_000, slug="groceries", name="Market / Gıda", month=12),
        _tx("expense", 100_000, slug="entertainment", name="Eğlence", month=12),
    ]
    metrics = compute_finance_metrics(
        curr,
        previous_transactions=prev,
        previous_period_start=date(2026, 11, 1),
        previous_period_end=date(2026, 11, 30),
    )
    cmp = metrics.comparison
    assert cmp.has_previous_period is True
    assert cmp.income_delta_minor == 500_000
    assert cmp.income_delta_pct == Decimal("10.00")
    assert cmp.expense_delta_minor == 200_000
    assert cmp.expense_delta_pct == Decimal("40.00")
    assert cmp.net_cashflow_delta_minor == 300_000

    by_slug = {c.category_slug: c for c in cmp.category_deltas}
    assert by_slug["groceries"].delta_pct == Decimal("20.00")
    assert by_slug["entertainment"].previous_minor == 0
    assert by_slug["entertainment"].delta_pct is None


def test_budget_filters_by_period_dates() -> None:
    txs = [
        _tx("expense", 100_000, slug="groceries", name="Market", month=11, day=30),
        _tx("expense", 200_000, slug="groceries", name="Market", month=12, day=1),
        _tx("expense", 150_000, slug="groceries", name="Market", month=12, day=31),
        _tx("expense", 900_000, slug="groceries", name="Market", year=2027, month=1, day=1),
    ]
    budgets = [
        BudgetInput(
            id="b-dec",
            category_slug="groceries",
            category_name="Market",
            limit_minor=500_000,
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 31),
        )
    ]
    metrics = compute_finance_metrics(txs, budgets=budgets)
    assert metrics.budgets[0].actual_minor == 350_000
    assert metrics.budgets[0].remaining_minor == 150_000
    assert metrics.budgets[0].status == "within_budget"
