"""Persistent user category override repository interface and in-memory store (FAZ 7)."""

import re
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, Field

_PUNCTUATION_RE = re.compile(r"[^\w\s]", flags=re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_merchant_pattern(description: str) -> str:
    """Normalize a Turkish transaction description into a stable matching key."""
    lowered = description.replace("İ", "i").replace("I", "ı").casefold()
    cleaned = _PUNCTUATION_RE.sub(" ", lowered)
    normalized = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return normalized[:240]


class CategoryOverrideRecord(BaseModel):
    """Saved user correction mapping a normalized description pattern to a category."""

    user_id: UUID
    normalized_pattern: str = Field(min_length=1, max_length=240)
    category_slug: str = Field(min_length=1, max_length=64)
    category_id: UUID | None = None
    updated_at: datetime


class CategoryOverrideStore(Protocol):
    """Storage protocol for user-scoped persistent category corrections."""

    async def get_override(
        self,
        user_id: UUID,
        normalized_pattern: str,
    ) -> CategoryOverrideRecord | None:
        """Return the saved override for (user_id, normalized_pattern), if any."""
        ...

    async def upsert_override(
        self,
        user_id: UUID,
        normalized_pattern: str,
        category_slug: str,
        category_id: UUID | None = None,
    ) -> CategoryOverrideRecord:
        """Create or update a user-scoped category override."""
        ...

    async def list_overrides(self, user_id: UUID) -> list[CategoryOverrideRecord]:
        """List all overrides belonging strictly to user_id."""
        ...


class InMemoryCategoryOverrideStore:
    """Deterministic user-isolated in-memory override store for tests and orchestration."""

    def __init__(self) -> None:
        self._records: dict[tuple[UUID, str], CategoryOverrideRecord] = {}

    async def get_override(
        self,
        user_id: UUID,
        normalized_pattern: str,
    ) -> CategoryOverrideRecord | None:
        record = self._records.get((user_id, normalized_pattern))
        return record.model_copy() if record is not None else None

    async def upsert_override(
        self,
        user_id: UUID,
        normalized_pattern: str,
        category_slug: str,
        category_id: UUID | None = None,
    ) -> CategoryOverrideRecord:
        pattern = normalized_pattern.strip()
        if not pattern:
            raise ValueError("Kategori düzeltme deseni boş olamaz.")
        record = CategoryOverrideRecord(
            user_id=user_id,
            normalized_pattern=pattern[:240],
            category_slug=category_slug,
            category_id=category_id,
            updated_at=datetime.now(UTC),
        )
        self._records[(user_id, record.normalized_pattern)] = record
        return record.model_copy()

    async def list_overrides(self, user_id: UUID) -> list[CategoryOverrideRecord]:
        return [
            record.model_copy()
            for (owner_id, _), record in sorted(self._records.items(), key=lambda pair: pair[0][1])
            if owner_id == user_id
        ]
