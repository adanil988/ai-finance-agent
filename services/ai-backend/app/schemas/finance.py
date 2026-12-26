"""Pydantic v2 schemas for core finance entities (FAZ 3).

All monetary values use integer minor units (e.g. kuruş for TRY). Binary float
is intentionally disallowed across financial contracts.
"""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_MINOR_AMOUNT = 999_999_999_999

TransactionType = Literal["income", "expense", "debt_payment", "saving"]
TransactionSource = Literal["manual", "ai_extraction", "csv_import"]
CategoryKind = Literal["income", "expense", "debt_payment", "saving", "both"]
GoalStatus = Literal["active", "completed", "paused", "cancelled"]


def _require_tz_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Tarih/saat bilgisi saat dilimi (UTC/offset) içermelidir.")
    return value


def _strip_non_empty(value: str, *, field_label: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_label} boş olamaz.")
    return stripped


class CategoryOut(BaseModel):
    """Category record exposed to authenticated clients."""

    id: UUID
    user_id: UUID | None = None
    slug: str
    name_tr: str
    kind: CategoryKind
    is_essential: bool
    is_system: bool
    sort_order: int


class TransactionCreate(BaseModel):
    """Payload for creating a manual transaction."""

    type: TransactionType
    description: str = Field(min_length=1, max_length=500)
    amount_minor: int = Field(gt=0, le=MAX_MINOR_AMOUNT)
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    occurred_at: datetime
    category_id: UUID | None = None
    account_id: UUID | None = None
    is_approximate: bool = False
    source: TransactionSource = "manual"

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        return _strip_non_empty(value, field_label="Açıklama")

    @field_validator("occurred_at")
    @classmethod
    def validate_occurred_at(cls, value: datetime) -> datetime:
        return _require_tz_aware(value)


class TransactionUpdate(BaseModel):
    """Partial update payload for an existing transaction."""

    type: TransactionType | None = None
    description: str | None = Field(default=None, min_length=1, max_length=500)
    amount_minor: int | None = Field(default=None, gt=0, le=MAX_MINOR_AMOUNT)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    occurred_at: datetime | None = None
    category_id: UUID | None = None
    is_approximate: bool | None = None

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_non_empty(value, field_label="Açıklama")

    @field_validator("occurred_at")
    @classmethod
    def validate_occurred_at(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return _require_tz_aware(value)


class TransactionOut(BaseModel):
    """Stored transaction record."""

    id: UUID
    user_id: UUID
    account_id: UUID | None = None
    category_id: UUID | None = None
    type: TransactionType
    description: str
    amount_minor: int
    currency: str
    occurred_at: datetime
    is_approximate: bool
    source: TransactionSource
    created_at: datetime
    updated_at: datetime


class BudgetCreate(BaseModel):
    """Payload for creating a monthly or custom-period budget."""

    category_id: UUID | None = None
    period_start: date
    period_end: date
    limit_minor: int = Field(gt=0, le=MAX_MINOR_AMOUNT)
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")

    @model_validator(mode="after")
    def validate_period_order(self) -> "BudgetCreate":
        if self.period_end < self.period_start:
            raise ValueError("Bitiş tarihi başlangıç tarihinden önce olamaz.")
        return self


class BudgetOut(BaseModel):
    """Stored budget record."""

    id: UUID
    user_id: UUID
    category_id: UUID | None = None
    period_start: date
    period_end: date
    limit_minor: int
    currency: str
    created_at: datetime
    updated_at: datetime


class SavingsGoalCreate(BaseModel):
    """Payload for creating a savings goal."""

    title: str = Field(min_length=1, max_length=150)
    target_minor: int = Field(gt=0, le=MAX_MINOR_AMOUNT)
    current_minor: int = Field(default=0, ge=0, le=MAX_MINOR_AMOUNT)
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    target_date: date | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _strip_non_empty(value, field_label="Hedef başlığı")


class SavingsGoalUpdate(BaseModel):
    """Partial update payload for a savings goal."""

    title: str | None = Field(default=None, min_length=1, max_length=150)
    target_minor: int | None = Field(default=None, gt=0, le=MAX_MINOR_AMOUNT)
    current_minor: int | None = Field(default=None, ge=0, le=MAX_MINOR_AMOUNT)
    target_date: date | None = None
    status: GoalStatus | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_non_empty(value, field_label="Hedef başlığı")


class SavingsGoalOut(BaseModel):
    """Stored savings goal record."""

    id: UUID
    user_id: UUID
    title: str
    target_minor: int
    current_minor: int
    currency: str
    target_date: date | None = None
    status: GoalStatus
    created_at: datetime
    updated_at: datetime
