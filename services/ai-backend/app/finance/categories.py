"""Canonical 17-category Turkish taxonomy matching Supabase seed data (FAZ 3/7)."""

from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.finance import CategoryKind


class CategoryDictionaryEntry(BaseModel):
    """Single category entry passed to categorization and validation logic."""

    category_id: UUID | None = None
    slug: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")
    name_tr: str = Field(min_length=1, max_length=100)
    kind: CategoryKind
    is_essential: bool = False
    is_system: bool = True
    sort_order: int = 100


STANDARD_CATEGORIES: tuple[CategoryDictionaryEntry, ...] = (
    CategoryDictionaryEntry(
        slug="salary_income",
        name_tr="Maaş / Düzenli Gelir",
        kind="income",
        is_essential=False,
        is_system=True,
        sort_order=1,
    ),
    CategoryDictionaryEntry(
        slug="other_income",
        name_tr="Ek Gelir",
        kind="income",
        is_essential=False,
        is_system=True,
        sort_order=2,
    ),
    CategoryDictionaryEntry(
        slug="housing",
        name_tr="Konut / Kira",
        kind="expense",
        is_essential=True,
        is_system=True,
        sort_order=10,
    ),
    CategoryDictionaryEntry(
        slug="utilities",
        name_tr="Faturalar",
        kind="expense",
        is_essential=True,
        is_system=True,
        sort_order=20,
    ),
    CategoryDictionaryEntry(
        slug="groceries",
        name_tr="Market / Gıda",
        kind="expense",
        is_essential=True,
        is_system=True,
        sort_order=30,
    ),
    CategoryDictionaryEntry(
        slug="dining_out",
        name_tr="Restoran / Dışarıda Yemek",
        kind="expense",
        is_essential=False,
        is_system=True,
        sort_order=40,
    ),
    CategoryDictionaryEntry(
        slug="transportation",
        name_tr="Ulaşım",
        kind="expense",
        is_essential=True,
        is_system=True,
        sort_order=50,
    ),
    CategoryDictionaryEntry(
        slug="health",
        name_tr="Sağlık",
        kind="expense",
        is_essential=True,
        is_system=True,
        sort_order=60,
    ),
    CategoryDictionaryEntry(
        slug="education",
        name_tr="Eğitim",
        kind="expense",
        is_essential=True,
        is_system=True,
        sort_order=70,
    ),
    CategoryDictionaryEntry(
        slug="family_children",
        name_tr="Çocuk / Aile",
        kind="expense",
        is_essential=True,
        is_system=True,
        sort_order=80,
    ),
    CategoryDictionaryEntry(
        slug="clothing_care",
        name_tr="Giyim / Kişisel Bakım",
        kind="expense",
        is_essential=False,
        is_system=True,
        sort_order=90,
    ),
    CategoryDictionaryEntry(
        slug="entertainment",
        name_tr="Eğlence",
        kind="expense",
        is_essential=False,
        is_system=True,
        sort_order=100,
    ),
    CategoryDictionaryEntry(
        slug="subscriptions",
        name_tr="Abonelikler",
        kind="expense",
        is_essential=False,
        is_system=True,
        sort_order=110,
    ),
    CategoryDictionaryEntry(
        slug="debt_payment",
        name_tr="Borç / Kredi Ödemesi",
        kind="debt_payment",
        is_essential=True,
        is_system=True,
        sort_order=120,
    ),
    CategoryDictionaryEntry(
        slug="savings",
        name_tr="Tasarruf",
        kind="saving",
        is_essential=False,
        is_system=True,
        sort_order=130,
    ),
    CategoryDictionaryEntry(
        slug="taxes_official",
        name_tr="Vergi / Resmi Ödeme",
        kind="expense",
        is_essential=True,
        is_system=True,
        sort_order=140,
    ),
    CategoryDictionaryEntry(
        slug="other",
        name_tr="Diğer",
        kind="both",
        is_essential=False,
        is_system=True,
        sort_order=999,
    ),
)

STANDARD_CATEGORY_SLUGS: tuple[str, ...] = tuple(entry.slug for entry in STANDARD_CATEGORIES)
STANDARD_CATEGORY_MAP: dict[str, CategoryDictionaryEntry] = {
    entry.slug: entry for entry in STANDARD_CATEGORIES
}


def build_active_category_map(
    custom_categories: list[CategoryDictionaryEntry] | None = None,
) -> dict[str, CategoryDictionaryEntry]:
    """Return active slug -> entry map anchored on the 17 standard categories.

    Database/user-supplied entries enrich matching slugs (e.g. injecting real UUID
    ``category_id`` values) or add user-defined custom categories.
    """
    active: dict[str, CategoryDictionaryEntry] = {
        entry.slug: entry.model_copy() for entry in STANDARD_CATEGORIES
    }
    if custom_categories:
        for entry in custom_categories:
            active[entry.slug] = entry.model_copy()
    return active


def is_category_kind_compatible(item_kind: str, category_kind: CategoryKind) -> bool:
    """Return True if an extracted item kind can legitimately belong to category_kind."""
    if category_kind == "both":
        return True
    if item_kind == "saving_goal":
        return category_kind == "saving"
    return item_kind == category_kind
