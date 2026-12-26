"""Unit tests for FAZ 3 Pydantic v2 finance contracts."""

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.schemas.finance import BudgetCreate, SavingsGoalCreate, TransactionCreate


def test_valid_transaction_create_uses_integer_minor_units() -> None:
    tx = TransactionCreate(
        type="expense",
        description="  Market alışverişi  ",
        amount_minor=650_050,
        currency="TRY",
        occurred_at=datetime(2026, 12, 15, 10, 30, tzinfo=UTC),
    )
    assert tx.description == "Market alışverişi"
    assert isinstance(tx.amount_minor, int)
    assert tx.amount_minor == 650_050


@pytest.mark.parametrize("bad_amount", [0, -100])
def test_transaction_rejects_non_positive_amount(bad_amount: int) -> None:
    with pytest.raises(ValidationError):
        TransactionCreate(
            type="income",
            description="Test",
            amount_minor=bad_amount,
            currency="TRY",
            occurred_at=datetime(2026, 12, 15, 10, 0, tzinfo=UTC),
        )


@pytest.mark.parametrize("bad_currency", ["TL", "try", "US", "EURO"])
def test_transaction_rejects_invalid_iso_currency(bad_currency: str) -> None:
    with pytest.raises(ValidationError):
        TransactionCreate(
            type="expense",
            description="Test",
            amount_minor=1000,
            currency=bad_currency,
            occurred_at=datetime(2026, 12, 15, 10, 0, tzinfo=UTC),
        )


def test_transaction_rejects_naive_datetime() -> None:
    with pytest.raises(ValidationError):
        TransactionCreate(
            type="expense",
            description="Test",
            amount_minor=1000,
            currency="TRY",
            occurred_at=datetime(2026, 12, 15, 10, 0),
        )


def test_budget_rejects_end_before_start() -> None:
    with pytest.raises(ValidationError):
        BudgetCreate(
            period_start=date(2026, 12, 31),
            period_end=date(2026, 12, 1),
            limit_minor=3_500_000,
            currency="TRY",
        )


def test_savings_goal_defaults_current_to_zero() -> None:
    goal = SavingsGoalCreate(title="  3 Aylık Birikim  ", target_minor=2_000_000)
    assert goal.title == "3 Aylık Birikim"
    assert goal.current_minor == 0
    assert goal.currency == "TRY"
