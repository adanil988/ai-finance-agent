"""Safe two-phase CSV transaction importer with formula-injection protection (FAZ 12).

Zero binary float is used: Turkish and ISO monetary strings are parsed directly into
integer minor units (`int`, e.g. kuruş for TRY).
"""

import csv
import io
import re
from datetime import UTC, date, datetime
from datetime import time as dt_time
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.repositories.category_overrides import normalize_merchant_pattern
from app.schemas.finance import MAX_MINOR_AMOUNT, TransactionType

MAX_CSV_BYTES = 4 * 1024 * 1024
MAX_CSV_ROWS = 2_000
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def sanitize_csv_cell(value: str) -> tuple[str, bool]:
    """Neutralize spreadsheet formula injection payloads."""
    stripped = value.strip()
    if stripped.startswith(_FORMULA_PREFIXES):
        # Prefix with a single quote so Excel/Sheets treat it strictly as plain text.
        return f"'{stripped}", True
    return stripped, False


def parse_turkish_money_to_minor(raw: str) -> tuple[int, bool]:
    """Parse TR/EN money strings into ``(abs_minor_units, is_negative)`` with zero float."""
    text = raw.strip()
    if not text:
        raise ValueError("Tutar alanı boş.")

    negative = False
    if text.startswith("-"):
        negative = True
        text = text[1:].strip()
    elif text.startswith("+"):
        text = text[1:].strip()

    cleaned = re.sub(r"\s*(TL|TRY|USD|EUR|₺|\$|€)\s*$", "", text, flags=re.IGNORECASE)
    cleaned = cleaned.replace(" ", "").replace("\u00a0", "")
    if not cleaned:
        raise ValueError("Geçerli sayısal tutar bulunamadı.")

    # Determine decimal separator cleanly
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            # Turkish style: 1.250,50
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            # US style: 1,250.50
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        if len(parts) == 2 and len(parts[1]) <= 2:
            cleaned = f"{parts[0]}.{parts[1]}"
        else:
            raise ValueError("Geçersiz ondalık biçimi.")
    elif "." in cleaned:
        parts = cleaned.split(".")
        if len(parts) == 2 and len(parts[1]) <= 2:
            pass
        elif all(len(p) == 3 for p in parts[1:]):
            # Thousands separators only: 15.000
            cleaned = "".join(parts)
        else:
            raise ValueError("Geçersiz binlik/ondalık biçimi.")

    if not re.fullmatch(r"\d+(?:\.\d{1,2})?", cleaned):
        raise ValueError("Tutar en fazla 2 ondalık basamak içeren bir sayı olmalıdır.")

    if "." in cleaned:
        whole_str, frac_str = cleaned.split(".", 1)
        frac_str = frac_str.ljust(2, "0")
    else:
        whole_str, frac_str = cleaned, "00"

    minor = int(whole_str) * 100 + int(frac_str)
    if minor <= 0 or minor > MAX_MINOR_AMOUNT:
        raise ValueError("Tutar izin verilen aralığın dışında.")
    return minor, negative


def parse_csv_date(raw: str) -> date:
    """Parse ISO (YYYY-MM-DD) or Turkish (DD.MM.YYYY / DD/MM/YYYY) date strings."""
    text = raw.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Desteklenmeyen tarih biçimi: {text}")


def _parse_tx_type(raw: str | None, *, is_negative: bool) -> TransactionType:
    if raw:
        val = raw.replace("İ", "i").replace("I", "ı").casefold().strip()
        if val in ("income", "gelir", "maaş", "maas"):
            return "income"
        if val in ("debt_payment", "borç", "borc", "kredi"):
            return "debt_payment"
        if val in ("saving", "savings", "tasarruf", "birikim"):
            return "saving"
        if val in ("expense", "gider", "harcama"):
            return "expense"
    return "expense" if is_negative else "income"


def decode_csv_bytes(raw_bytes: bytes) -> str:
    """Decode CSV payload strictly within MAX_CSV_BYTES."""
    if len(raw_bytes) > MAX_CSV_BYTES:
        raise ValueError(f"CSV dosya boyutu {MAX_CSV_BYTES // (1024 * 1024)} MB sınırını aşıyor.")
    for encoding in ("utf-8-sig", "utf-8", "cp1254"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("CSV dosya karakter kodlaması okunamadı (UTF-8 önerilir).")


class ColumnMapping(BaseModel):
    """User-selected CSV column mapping."""

    date_column: str = Field(min_length=1, max_length=100)
    description_column: str = Field(min_length=1, max_length=100)
    amount_column: str = Field(min_length=1, max_length=100)
    currency_column: str | None = Field(default=None, max_length=100)
    type_column: str | None = Field(default=None, max_length=100)
    default_currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")


class CSVRowPreview(BaseModel):
    """Parsed preview row prior to user commit confirmation."""

    row_number: int = Field(ge=2)
    occurred_date: date | None = None
    description: str = ""
    amount_minor: int | None = None
    currency: str = "TRY"
    tx_type: TransactionType = "expense"
    is_valid: bool = False
    is_duplicate: bool = False
    formula_injection_detected: bool = False
    error_message: str | None = None


class CSVImportPreview(BaseModel):
    """Complete preview summary (never writes to database)."""

    preview_id: UUID = Field(default_factory=uuid4)
    filename: str
    headers: list[str]
    total_rows: int = Field(ge=0)
    valid_count: int = Field(ge=0)
    duplicate_count: int = Field(ge=0)
    error_count: int = Field(ge=0)
    formula_warning_count: int = Field(ge=0)
    rows: list[CSVRowPreview]


class CSVImportRecord(BaseModel):
    """Committed or previewed import audit record."""

    id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    filename: str
    row_count: int = Field(ge=0)
    imported_count: int = Field(ge=0)
    duplicate_count: int = Field(ge=0)
    error_count: int = Field(ge=0)
    status: Literal["previewed", "committed", "failed", "cancelled"] = "committed"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def _row_signature(
    occurred_date: date,
    description: str,
    amount_minor: int,
    currency: str,
    tx_type: str,
) -> tuple[date, str, int, str, str]:
    clean_desc = description.lstrip("'")
    return (occurred_date, normalize_merchant_pattern(clean_desc), amount_minor, currency, tx_type)


def preview_csv_import(
    csv_text: str,
    *,
    filename: str,
    mapping: ColumnMapping,
    existing_signatures: set[tuple[date, str, int, str, str]] | None = None,
) -> CSVImportPreview:
    """Parse, validate, neutralize formulas, and detect duplicates without persisting."""
    if len(csv_text.encode("utf-8")) > MAX_CSV_BYTES:
        raise ValueError(f"CSV içeriği {MAX_CSV_BYTES // (1024 * 1024)} MB sınırını aşıyor.")

    # Auto-detect comma vs semicolon delimiter for Turkish Excel exports
    sample = csv_text[:2048]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(csv_text), delimiter=delimiter)
    headers = [h.strip() for h in (reader.fieldnames or []) if h is not None]
    if not headers:
        raise ValueError("CSV başlık satırı bulunamadı.")

    for required in (mapping.date_column, mapping.description_column, mapping.amount_column):
        if required not in headers:
            raise ValueError(f"Eşleştirilen sütun CSV içinde bulunamadı: {required}")

    seen: set[tuple[date, str, int, str, str]] = set(existing_signatures or ())
    rows: list[CSVRowPreview] = []
    valid_count = 0
    duplicate_count = 0
    error_count = 0
    formula_warning_count = 0

    for idx, raw_row in enumerate(reader, start=2):
        if idx - 1 > MAX_CSV_ROWS:
            raise ValueError(f"CSV satır sayısı {MAX_CSV_ROWS} sınırını aşıyor.")

        raw_date = (raw_row.get(mapping.date_column) or "").strip()
        raw_desc_unclean = raw_row.get(mapping.description_column) or ""
        raw_amount = (raw_row.get(mapping.amount_column) or "").strip()
        raw_currency = (
            (raw_row.get(mapping.currency_column) or "").strip().upper()
            if mapping.currency_column
            else ""
        )
        raw_type = raw_row.get(mapping.type_column) if mapping.type_column else None

        safe_desc, formula_hit = sanitize_csv_cell(raw_desc_unclean)
        if formula_hit:
            formula_warning_count += 1

        try:
            if not raw_desc_unclean.strip():
                raise ValueError("Açıklama boş olamaz.")
            occurred_date = parse_csv_date(raw_date)
            amount_minor, is_negative = parse_turkish_money_to_minor(raw_amount)
            currency = raw_currency or mapping.default_currency
            if not _ISO_CURRENCY_RE.match(currency):
                raise ValueError(f"Geçersiz para birimi: {currency}")
            tx_type = _parse_tx_type(raw_type, is_negative=is_negative)
            sig = _row_signature(occurred_date, safe_desc, amount_minor, currency, tx_type)
            is_duplicate = sig in seen
            if is_duplicate:
                duplicate_count += 1
            else:
                seen.add(sig)
                valid_count += 1

            rows.append(
                CSVRowPreview(
                    row_number=idx,
                    occurred_date=occurred_date,
                    description=safe_desc[:500],
                    amount_minor=amount_minor,
                    currency=currency,
                    tx_type=tx_type,
                    is_valid=True,
                    is_duplicate=is_duplicate,
                    formula_injection_detected=formula_hit,
                )
            )
        except ValueError as exc:
            error_count += 1
            rows.append(
                CSVRowPreview(
                    row_number=idx,
                    description=safe_desc[:500],
                    currency=mapping.default_currency,
                    is_valid=False,
                    formula_injection_detected=formula_hit,
                    error_message=str(exc),
                )
            )

    return CSVImportPreview(
        filename=filename[:200],
        headers=headers,
        total_rows=len(rows),
        valid_count=valid_count,
        duplicate_count=duplicate_count,
        error_count=error_count,
        formula_warning_count=formula_warning_count,
        rows=rows,
    )


def build_commit_transactions(
    preview: CSVImportPreview,
    *,
    confirmed: bool,
) -> list[dict[str, object]]:
    """Return normalized transaction dicts ONLY when explicitly confirmed by the user."""
    if not confirmed:
        raise ValueError("Kullanıcı onayı olmadan CSV kayıtları veritabanına yazılamaz.")

    records: list[dict[str, object]] = []
    for row in preview.rows:
        if (
            not row.is_valid
            or row.is_duplicate
            or row.occurred_date is None
            or row.amount_minor is None
        ):
            continue
        records.append(
            {
                "type": row.tx_type,
                "description": row.description,
                "amount_minor": row.amount_minor,
                "currency": row.currency,
                "occurred_at": datetime.combine(row.occurred_date, dt_time(12, 0), tzinfo=UTC),
                "is_approximate": False,
                "source": "csv_import",
            }
        )
    return records
