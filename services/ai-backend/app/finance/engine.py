"""Deterministic Finance Engine calculations using integer minor units and Decimal.

Zero LLM calls and zero binary float arithmetic are used in this module.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from app.finance.models import (
    BudgetInput,
    BudgetStatus,
    BudgetVariance,
    CategoryBreakdown,
    CategoryPeriodDelta,
    DebtBurdenMetrics,
    DebtRiskBand,
    FinanceMetrics,
    FinanceTransactionInput,
    GoalProgress,
    PeriodComparison,
    SavingsGoalInput,
)

_PCT_QUANT = Decimal("0.01")
_HUNDRED = Decimal("100")
_ZERO_PCT = Decimal("0.00")


def quantize_pct(value: Decimal) -> Decimal:
    """Round a Decimal percentage to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(_PCT_QUANT, rounding=ROUND_HALF_UP)


def to_percent(numerator_minor: int, denominator_minor: int) -> Decimal | None:
    """Compute (numerator / denominator) * 100 as Decimal, or None when denominator <= 0."""
    if denominator_minor <= 0:
        return None
    raw = (Decimal(numerator_minor) * _HUNDRED) / Decimal(denominator_minor)
    return quantize_pct(raw)


def ceil_div_minor(remaining_minor: int, divisor: int) -> int:
    """Exact integer ceiling division for minor-unit amounts."""
    if remaining_minor <= 0 or divisor <= 0:
        return 0
    return (remaining_minor + divisor - 1) // divisor


def _filter_by_currency(
    transactions: Sequence[FinanceTransactionInput],
    currency: str,
) -> tuple[list[FinanceTransactionInput], int]:
    matched = [tx for tx in transactions if tx.currency == currency]
    excluded = len(transactions) - len(matched)
    return matched, excluded


def _tx_utc_date(tx: FinanceTransactionInput) -> date:
    return tx.occurred_at.astimezone(UTC).date()


def calculate_total_income_minor(
    transactions: Sequence[FinanceTransactionInput],
    currency: str = "TRY",
) -> int:
    """Sum income transactions matching currency."""
    matched, _ = _filter_by_currency(transactions, currency)
    return sum(tx.amount_minor for tx in matched if tx.type == "income")


def calculate_total_expense_minor(
    transactions: Sequence[FinanceTransactionInput],
    currency: str = "TRY",
) -> int:
    """Sum expense transactions matching currency (excludes debt payments and savings)."""
    matched, _ = _filter_by_currency(transactions, currency)
    return sum(tx.amount_minor for tx in matched if tx.type == "expense")


def calculate_total_debt_payment_minor(
    transactions: Sequence[FinanceTransactionInput],
    currency: str = "TRY",
) -> int:
    """Sum debt_payment transactions matching currency."""
    matched, _ = _filter_by_currency(transactions, currency)
    return sum(tx.amount_minor for tx in matched if tx.type == "debt_payment")


def calculate_total_saving_minor(
    transactions: Sequence[FinanceTransactionInput],
    currency: str = "TRY",
) -> int:
    """Sum explicit saving transactions matching currency."""
    matched, _ = _filter_by_currency(transactions, currency)
    return sum(tx.amount_minor for tx in matched if tx.type == "saving")


def calculate_net_cashflow_minor(
    income_minor: int,
    expense_minor: int,
    debt_payment_minor: int = 0,
) -> int:
    """Net cashflow before explicit savings allocations: income - expense - debt_payment."""
    return income_minor - expense_minor - debt_payment_minor


def calculate_category_breakdowns(
    transactions: Sequence[FinanceTransactionInput],
    currency: str = "TRY",
) -> list[CategoryBreakdown]:
    """Aggregate expense and debt_payment outflows by category deterministically."""
    matched, _ = _filter_by_currency(transactions, currency)
    outflows = [tx for tx in matched if tx.type in ("expense", "debt_payment")]

    total_outflow = sum(tx.amount_minor for tx in outflows)
    total_expense = sum(tx.amount_minor for tx in outflows if tx.type == "expense")

    grouped_total: dict[str, int] = defaultdict(int)
    grouped_expense: dict[str, int] = defaultdict(int)
    grouped_count: dict[str, int] = defaultdict(int)
    grouped_name: dict[str, str] = {}
    grouped_essential: dict[str, bool] = {}

    for tx in outflows:
        slug = tx.category_slug
        grouped_total[slug] += tx.amount_minor
        if tx.type == "expense":
            grouped_expense[slug] += tx.amount_minor
        grouped_count[slug] += 1
        grouped_name.setdefault(slug, tx.category_name)
        grouped_essential[slug] = grouped_essential.get(slug, False) or tx.is_essential

    breakdowns: list[CategoryBreakdown] = []
    for slug in grouped_total:
        cat_total = grouped_total[slug]
        cat_expense = grouped_expense[slug]
        outflow_share = to_percent(cat_total, total_outflow)
        expense_share = to_percent(cat_expense, total_expense)
        breakdowns.append(
            CategoryBreakdown(
                category_slug=slug,
                category_name=grouped_name[slug],
                is_essential=grouped_essential[slug],
                total_minor=cat_total,
                transaction_count=grouped_count[slug],
                share_of_outflow_pct=outflow_share if outflow_share is not None else _ZERO_PCT,
                share_of_expense_pct=expense_share if expense_share is not None else _ZERO_PCT,
            )
        )

    breakdowns.sort(key=lambda item: (-item.total_minor, item.category_slug))
    return breakdowns


def calculate_budget_variances(
    transactions: Sequence[FinanceTransactionInput],
    budgets: Sequence[BudgetInput],
    currency: str = "TRY",
) -> list[BudgetVariance]:
    """Compare actual spending within each budget's period and optional category."""
    matched_tx, _ = _filter_by_currency(transactions, currency)
    outflows = [tx for tx in matched_tx if tx.type in ("expense", "debt_payment")]
    matched_budgets = [b for b in budgets if b.currency == currency]

    results: list[BudgetVariance] = []
    for budget in matched_budgets:
        actual = 0
        for tx in outflows:
            tx_date = _tx_utc_date(tx)
            if not (budget.period_start <= tx_date <= budget.period_end):
                continue
            if budget.category_slug is not None and tx.category_slug != budget.category_slug:
                continue
            actual += tx.amount_minor

        remaining = budget.limit_minor - actual
        variance = actual - budget.limit_minor
        util_pct = to_percent(actual, budget.limit_minor)
        utilization = util_pct if util_pct is not None else _ZERO_PCT

        status: BudgetStatus
        if utilization >= Decimal("100.00"):
            status = "over_budget"
        elif utilization >= Decimal("85.00"):
            status = "near_limit"
        else:
            status = "within_budget"

        results.append(
            BudgetVariance(
                budget_id=budget.id,
                category_slug=budget.category_slug,
                category_name=budget.category_name,
                limit_minor=budget.limit_minor,
                actual_minor=actual,
                remaining_minor=remaining,
                variance_minor=variance,
                utilization_pct=utilization,
                status=status,
            )
        )

    return results


def calculate_savings_rate_pct(net_cashflow_minor: int, total_income_minor: int) -> Decimal | None:
    """Calculate net savings rate percentage relative to total income."""
    return to_percent(net_cashflow_minor, total_income_minor)


def calculate_debt_burden(debt_payment_minor: int, total_income_minor: int) -> DebtBurdenMetrics:
    """Calculate debt-to-income ratio and classify into an explainable risk band."""
    if debt_payment_minor <= 0:
        return DebtBurdenMetrics(
            total_debt_payment_minor=0,
            debt_to_income_pct=_ZERO_PCT if total_income_minor > 0 else None,
            risk_band="none",
        )

    ratio = to_percent(debt_payment_minor, total_income_minor)
    if ratio is None:
        return DebtBurdenMetrics(
            total_debt_payment_minor=debt_payment_minor,
            debt_to_income_pct=None,
            risk_band="no_income_baseline",
        )

    band: DebtRiskBand
    if ratio < Decimal("20.00"):
        band = "healthy"
    elif ratio < Decimal("35.00"):
        band = "moderate"
    elif ratio < Decimal("50.00"):
        band = "elevated"
    else:
        band = "high"

    return DebtBurdenMetrics(
        total_debt_payment_minor=debt_payment_minor,
        debt_to_income_pct=ratio,
        risk_band=band,
    )


def _months_until(reference_date: date, target_date: date) -> int:
    if target_date < reference_date:
        return 0
    month_diff = (target_date.year - reference_date.year) * 12 + (
        target_date.month - reference_date.month
    )
    if target_date.day > reference_date.day:
        month_diff += 1
    return max(1, month_diff)


def calculate_goal_progress(
    goals: Sequence[SavingsGoalInput],
    currency: str = "TRY",
    *,
    reference_date: date | None = None,
    monthly_net_cashflow_minor: int | None = None,
) -> list[GoalProgress]:
    """Evaluate savings goals with exact ceiling-rounded monthly required savings."""
    ref = reference_date or datetime.now(UTC).date()
    matched_goals = [g for g in goals if g.currency == currency]
    results: list[GoalProgress] = []

    for goal in matched_goals:
        remaining = max(0, goal.target_minor - goal.current_minor)
        completion = to_percent(goal.current_minor, goal.target_minor)
        completion_pct = completion if completion is not None else _ZERO_PCT

        if remaining == 0:
            results.append(
                GoalProgress(
                    goal_id=goal.id,
                    title=goal.title,
                    target_minor=goal.target_minor,
                    current_minor=goal.current_minor,
                    remaining_minor=0,
                    completion_pct=completion_pct,
                    months_remaining=0,
                    required_monthly_saving_minor=0,
                    is_achievable_with_net_cashflow=True,
                    status_note="Hedefe ulaşıldı.",
                )
            )
            continue

        if goal.target_date is None:
            results.append(
                GoalProgress(
                    goal_id=goal.id,
                    title=goal.title,
                    target_minor=goal.target_minor,
                    current_minor=goal.current_minor,
                    remaining_minor=remaining,
                    completion_pct=completion_pct,
                    months_remaining=None,
                    required_monthly_saving_minor=None,
                    is_achievable_with_net_cashflow=None,
                    status_note=(
                        "Hedef tarih belirtilmediği için aylık birikim tutarı hesaplanmadı."
                    ),
                )
            )
            continue

        months = _months_until(ref, goal.target_date)
        if months == 0:
            results.append(
                GoalProgress(
                    goal_id=goal.id,
                    title=goal.title,
                    target_minor=goal.target_minor,
                    current_minor=goal.current_minor,
                    remaining_minor=remaining,
                    completion_pct=completion_pct,
                    months_remaining=0,
                    required_monthly_saving_minor=remaining,
                    is_achievable_with_net_cashflow=(
                        monthly_net_cashflow_minor >= remaining
                        if monthly_net_cashflow_minor is not None
                        else None
                    ),
                    status_note="Hedef tarihi geçmiş; kalan tutarın tamamı gerekiyor.",
                )
            )
            continue

        required_monthly = ceil_div_minor(remaining, months)
        achievable = (
            monthly_net_cashflow_minor >= required_monthly
            if monthly_net_cashflow_minor is not None
            else None
        )
        note = (
            f"Hedef için yaklaşık {months} ay boyunca aylık en az "
            f"{required_monthly} minor unit birikim gerekiyor."
        )
        results.append(
            GoalProgress(
                goal_id=goal.id,
                title=goal.title,
                target_minor=goal.target_minor,
                current_minor=goal.current_minor,
                remaining_minor=remaining,
                completion_pct=completion_pct,
                months_remaining=months,
                required_monthly_saving_minor=required_monthly,
                is_achievable_with_net_cashflow=achievable,
                status_note=note,
            )
        )

    return results


def compare_periods(
    current_transactions: Sequence[FinanceTransactionInput],
    previous_transactions: Sequence[FinanceTransactionInput] | None,
    currency: str = "TRY",
    *,
    previous_period_start: date | None = None,
    previous_period_end: date | None = None,
) -> PeriodComparison:
    """Compare current period against previous period without inventing missing trends."""
    if not previous_transactions:
        return PeriodComparison(
            has_previous_period=False,
            previous_period_start=previous_period_start,
            previous_period_end=previous_period_end,
        )

    prev_matched, _ = _filter_by_currency(previous_transactions, currency)
    if not prev_matched:
        return PeriodComparison(
            has_previous_period=False,
            previous_period_start=previous_period_start,
            previous_period_end=previous_period_end,
        )

    curr_income = calculate_total_income_minor(current_transactions, currency)
    curr_expense = calculate_total_expense_minor(current_transactions, currency)
    curr_debt = calculate_total_debt_payment_minor(current_transactions, currency)
    curr_net = calculate_net_cashflow_minor(curr_income, curr_expense, curr_debt)

    prev_income = calculate_total_income_minor(prev_matched, currency)
    prev_expense = calculate_total_expense_minor(prev_matched, currency)
    prev_debt = calculate_total_debt_payment_minor(prev_matched, currency)
    prev_net = calculate_net_cashflow_minor(prev_income, prev_expense, prev_debt)

    income_delta = curr_income - prev_income
    expense_delta = curr_expense - prev_expense
    net_delta = curr_net - prev_net

    curr_cats = {
        c.category_slug: c for c in calculate_category_breakdowns(current_transactions, currency)
    }
    prev_cats = {c.category_slug: c for c in calculate_category_breakdowns(prev_matched, currency)}
    all_slugs = sorted(set(curr_cats) | set(prev_cats))

    cat_deltas: list[CategoryPeriodDelta] = []
    for slug in all_slugs:
        curr_cat = curr_cats.get(slug)
        prev_cat = prev_cats.get(slug)
        c_val = curr_cat.total_minor if curr_cat else 0
        p_val = prev_cat.total_minor if prev_cat else 0
        if curr_cat is not None:
            name = curr_cat.category_name
        elif prev_cat is not None:
            name = prev_cat.category_name
        else:
            name = slug
        delta = c_val - p_val
        cat_deltas.append(
            CategoryPeriodDelta(
                category_slug=slug,
                category_name=name,
                current_minor=c_val,
                previous_minor=p_val,
                delta_minor=delta,
                delta_pct=to_percent(delta, p_val),
            )
        )

    cat_deltas.sort(key=lambda item: (-abs(item.delta_minor), item.category_slug))

    return PeriodComparison(
        has_previous_period=True,
        previous_period_start=previous_period_start,
        previous_period_end=previous_period_end,
        income_delta_minor=income_delta,
        income_delta_pct=to_percent(income_delta, prev_income),
        expense_delta_minor=expense_delta,
        expense_delta_pct=to_percent(expense_delta, prev_expense),
        net_cashflow_delta_minor=net_delta,
        category_deltas=cat_deltas,
    )


def compute_finance_metrics(
    transactions: Sequence[FinanceTransactionInput],
    *,
    currency: str = "TRY",
    period_start: date | None = None,
    period_end: date | None = None,
    budgets: Sequence[BudgetInput] | None = None,
    goals: Sequence[SavingsGoalInput] | None = None,
    previous_transactions: Sequence[FinanceTransactionInput] | None = None,
    previous_period_start: date | None = None,
    previous_period_end: date | None = None,
    reference_date: date | None = None,
) -> FinanceMetrics:
    """Compute the full deterministic snapshot consumed by AI agents and dashboards."""
    matched, excluded_other = _filter_by_currency(transactions, currency)

    total_income = calculate_total_income_minor(matched, currency)
    total_expense = calculate_total_expense_minor(matched, currency)
    total_debt = calculate_total_debt_payment_minor(matched, currency)
    total_saving = calculate_total_saving_minor(matched, currency)
    total_outflow = total_expense + total_debt
    net_cashflow = calculate_net_cashflow_minor(total_income, total_expense, total_debt)
    discretionary_net = net_cashflow - total_saving

    essential_expense = sum(
        tx.amount_minor for tx in matched if tx.type == "expense" and tx.is_essential
    )
    non_essential_expense = total_expense - essential_expense
    approximate_count = sum(1 for tx in matched if tx.is_approximate)

    categories = calculate_category_breakdowns(matched, currency)
    budget_variances = calculate_budget_variances(matched, budgets or (), currency)
    debt_burden = calculate_debt_burden(total_debt, total_income)
    goal_progress = calculate_goal_progress(
        goals or (),
        currency,
        reference_date=reference_date or period_start,
        monthly_net_cashflow_minor=net_cashflow,
    )
    comparison = compare_periods(
        matched,
        previous_transactions,
        currency,
        previous_period_start=previous_period_start,
        previous_period_end=previous_period_end,
    )

    return FinanceMetrics(
        currency=currency,
        period_start=period_start,
        period_end=period_end,
        transaction_count=len(matched),
        approximate_count=approximate_count,
        excluded_other_currency_count=excluded_other,
        total_income_minor=total_income,
        total_expense_minor=total_expense,
        total_debt_payment_minor=total_debt,
        total_saving_minor=total_saving,
        total_outflow_minor=total_outflow,
        net_cashflow_minor=net_cashflow,
        discretionary_net_minor=discretionary_net,
        essential_expense_minor=essential_expense,
        non_essential_expense_minor=non_essential_expense,
        savings_rate_pct=calculate_savings_rate_pct(net_cashflow, total_income),
        explicit_saving_rate_pct=calculate_savings_rate_pct(total_saving, total_income),
        categories=categories,
        budgets=budget_variances,
        goals=goal_progress,
        debt_burden=debt_burden,
        comparison=comparison,
    )
