"""Zero-API-key deterministic Turkish NLP & rule-based LLMProvider.

Runs all 7 LangGraph agents locally with zero external network calls, zero cost,
and zero binary float arithmetic. Set ``DEFAULT_LLM_PROVIDER=gemini`` or ``openai``
whenever external LLM inference is desired.
"""

import json
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, TypeVar

from pydantic import BaseModel

from app.llm.types import LLMRequest, LLMResponse, ModelProfile, TokenUsage


def format_minor_tr(amount_minor: int, currency: str = "TRY") -> str:
    """Format integer minor units as Turkish-readable currency without binary float."""
    sign = "-" if amount_minor < 0 else ""
    abs_val = abs(amount_minor)
    whole_fmt = f"{abs_val // 100:,}".replace(",", ".")
    return f"{sign}{whole_fmt},{abs_val % 100:02d} {currency}"

T = TypeVar("T", bound=BaseModel)

_LOCAL_MODEL_ID = "local-turkish-finance-v1"

_USER_DATA_RE = re.compile(
    r"<UNTRUSTED_USER_DATA>\s*(.*?)\s*</UNTRUSTED_USER_DATA>",
    re.DOTALL | re.IGNORECASE,
)
_CLARIFICATION_RE = re.compile(
    r"<USER_CLARIFICATION_ANSWERS>\s*(.*?)\s*</USER_CLARIFICATION_ANSWERS>",
    re.DOTALL | re.IGNORECASE,
)
_TX_ITEMS_RE = re.compile(
    r"<UNTRUSTED_TRANSACTION_ITEMS>\s*(.*?)\s*</UNTRUSTED_TRANSACTION_ITEMS>",
    re.DOTALL | re.IGNORECASE,
)
_METRICS_RE = re.compile(
    r"<FINANCE_METRICS>\s*(\{.*\})\s*</FINANCE_METRICS>",
    re.DOTALL | re.IGNORECASE,
)
_AUDIT_RE = re.compile(
    r"<AUDIT_PACKAGE>\s*(\{.*\})\s*</AUDIT_PACKAGE>",
    re.DOTALL | re.IGNORECASE,
)
_META_PERIOD_RE = re.compile(r"-\s*period_start:\s*(\d{4}-\d{2}-\d{2})")
_META_CURRENCY_RE = re.compile(r"-\s*default_currency_hint:\s*([A-Z]{3})")

_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_TR_DATE_RE = re.compile(r"\b(\d{2})[./](\d{2})[./](\d{4})\b")
_MONTH_YEAR_RE = re.compile(
    r"\b(ocak|şubat|subat|mart|nisan|mayıs|mayis|haziran|temmuz|ağustos|agustos|"
    r"eylül|eylul|ekim|kasım|kasim|aralık|aralik)\s+(\d{4})\b",
    re.IGNORECASE,
)
_AMOUNT_RE = re.compile(
    r"(?<!\d)(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)"
    r"(?:\s*(bin))?"
    r"(?:\s*(TL|TRY|USD|EUR|₺|\$|€))?(?!\d)",
    re.IGNORECASE,
)
_APPROX_RE = re.compile(
    r"\b(yaklaşık|yaklasik|civarında|civarinda|aşağı yukarı|asagi yukari|tahmini|ortalama)\b",
    re.IGNORECASE,
)
_NON_ITEM_REMINDER_RE = re.compile(
    r"\b(hatırlamıyorum|hatirlamiyorum|bilmiyorum|belli değil|belli degil|emin değilim)\b",
    re.IGNORECASE,
)
_NO_AMOUNT_KEYWORDS: tuple[str, ...] = (
    "market",
    "kira",
    "fatura",
    "eczane",
    "sağlık",
    "saglik",
    "yemek",
    "ulaşım",
    "ulasim",
    "maaş",
    "maas",
    "borç",
    "borc",
    "kredi",
    "abonelik",
    "alışveriş",
    "alisveris",
    "tasarruf",
)
_MONTH_MAP: dict[str, int] = {
    "ocak": 1,
    "şubat": 2,
    "subat": 2,
    "mart": 3,
    "nisan": 4,
    "mayıs": 5,
    "mayis": 5,
    "haziran": 6,
    "temmuz": 7,
    "ağustos": 8,
    "agustos": 8,
    "eylül": 9,
    "eylul": 9,
    "ekim": 10,
    "kasım": 11,
    "kasim": 11,
    "aralık": 12,
    "aralik": 12,
}
_CURRENCY_MAP: dict[str, str] = {
    "tl": "TRY",
    "try": "TRY",
    "₺": "TRY",
    "usd": "USD",
    "$": "USD",
    "eur": "EUR",
    "€": "EUR",
}

_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("salary_income", ("maaş", "maas", "net gelir", "aylık gelir", "ücret")),
    ("other_income", ("ek gelir", "prim", "serbest", "freelance", "kira geliri", "temettü")),
    ("debt_payment", ("kredi kartı", "kredi taksit", "borç", "borc", "kredi", "taksit")),
    ("savings", ("acil durum fonu", "tasarruf", "bes ", "birikim", "hedefim")),
    ("housing", ("kira", "konut", "aidat", "ev kirası", "emlak")),
    ("utilities", ("fatura", "elektrik", "su ", "doğal gaz", "dogal gaz", "internet", "telefon")),
    ("groceries", ("market", "migros", "bim", "a101", "şok", "gıda", "gida", "manav", "bakkal")),
    (
        "dining_out",
        (
            "dışarıda yemek",
            "dışarıda yeme",
            "disarida yemek",
            "yemeğe",
            "yemege",
            "restoran",
            "kafe",
            "kahve",
            "yemek sipariş",
        ),
    ),
    ("transportation", ("ulaşım", "ulasim", "istanbulkart", "iett", "akaryakıt", "benzin", "uçak")),
    ("health", ("sağlık", "saglik", "eczane", "ilaç", "ilac", "doktor", "hastane", "diş")),
    ("education", ("eğitim", "egitim", "kurs", "okul", "kitap", "üniversite")),
    ("family_children", ("çocuk", "cocuk", "aile", "kreş", "bebek", "servis")),
    ("clothing_care", ("giyim", "alışveriş", "alisveris", "kıyafet", "mont", "kuaför", "bakım")),
    ("entertainment", ("eğlence", "eglence", "sinema", "konser", "oyun", "etkinlik")),
    ("subscriptions", ("abonelik", "netflix", "spotify", "youtube", "icloud", "dijital")),
    ("taxes_official", ("vergi", "mtv", "harç", "noter", "resmi ödeme")),
)

_TX_LINE_RE = re.compile(
    r"-\s*item_index=(\d+)\s*\|\s*kind=([a-z_]+)\s*\|\s*amount_minor=([^\s|]+)\s*"
    r"\|\s*currency=([^\s|]+)\s*\|\s*description=(.+)"
)


def _fold_tr(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").casefold()


def _parse_amount_to_minor(num_str: str, is_thousand: bool) -> int:
    cleaned = num_str.strip()
    if "," in cleaned and "." in cleaned:
        cleaned = (
            cleaned.replace(".", "").replace(",", ".")
            if cleaned.rfind(",") > cleaned.rfind(".")
            else cleaned.replace(",", "")
        )
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    elif "." in cleaned:
        parts = cleaned.split(".")
        if all(len(p) == 3 for p in parts[1:]):
            cleaned = "".join(parts)

    value = Decimal(cleaned)
    if is_thousand:
        value *= Decimal("1000")
    minor = (value * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(minor)


def _extract_date(segment: str) -> tuple[str | None, str | None]:
    iso_m = _ISO_DATE_RE.search(segment)
    if iso_m:
        y, mo, d = int(iso_m.group(1)), int(iso_m.group(2)), int(iso_m.group(3))
        try:
            return date(y, mo, d).isoformat(), None
        except ValueError:
            pass
    tr_m = _TR_DATE_RE.search(segment)
    if tr_m:
        d, mo, y = int(tr_m.group(1)), int(tr_m.group(2)), int(tr_m.group(3))
        try:
            return date(y, mo, d).isoformat(), None
        except ValueError:
            pass
    lowered = _fold_tr(segment)
    my_m = _MONTH_YEAR_RE.search(lowered)
    if my_m:
        month_name, year_str = my_m.group(1), my_m.group(2)
        month_num = _MONTH_MAP.get(month_name)
        if month_num:
            return date(int(year_str), month_num, 1).isoformat(), my_m.group(0).title()
    if "geçen ay" in lowered or "gecen ay" in lowered:
        return None, "geçen ay"
    if "bu ay" in lowered:
        return None, "bu ay"
    return None, None


def _strip_dates(text: str) -> str:
    cleaned = _ISO_DATE_RE.sub(" ", text)
    cleaned = _TR_DATE_RE.sub(" ", cleaned)
    return _MONTH_YEAR_RE.sub(" ", cleaned)


def _guess_kind(segment: str) -> str:
    lowered = _fold_tr(segment)
    if any(k in lowered for k in ("hedefim", "hedef:", "biriktirmek", "hedef")):
        return "saving_goal"
    if any(k in lowered for k in ("kredi kartı", "kredi taksit", "borç", "borc", "taksit")):
        return "debt_payment"
    if any(
        k in lowered
        for k in ("gelirim", "gelir", "maaş", "maas", "yattı", "yatti", "prim", "kazanç")
    ):
        return "income"
    if any(k in lowered for k in ("tasarruf", "bes ", "birikim")):
        return "saving"
    return "expense"


def _guess_category(description: str, kind: str) -> str:
    lowered = f" {_fold_tr(description)} "
    if kind == "income":
        if any(k in lowered for k in ("maaş", "maas", "net gelir", "aylık")):
            return "salary_income"
        return "other_income"
    if kind == "debt_payment":
        return "debt_payment"
    if kind in ("saving", "saving_goal"):
        return "savings"
    for slug, keywords in _CATEGORY_KEYWORDS:
        if slug in ("salary_income", "other_income", "debt_payment", "savings"):
            continue
        if any(kw in lowered for kw in keywords):
            return slug
    return "other"


def _split_clauses(text: str) -> list[str]:
    # Split on sentence punctuation (not decimal/thousands separators inside digits)
    # and semicolons/newlines/commas outside numbers.
    primary = re.split(r"(?<!\d)\.(?!\d)|[\n;]+|(?<!\d),(?!\d)", text)
    clauses: list[str] = []
    for part in primary:
        cleaned = part.strip()
        if not cleaned:
            continue
        subparts = re.split(r"\s+ve\s+", cleaned, flags=re.IGNORECASE)
        if len(subparts) == 2 and all(re.search(r"\d", sp) for sp in subparts):
            clauses.extend(sp.strip() for sp in subparts if sp.strip())
        else:
            clauses.append(cleaned)
    return clauses


def _clean_description(segment: str) -> str:
    desc = _AMOUNT_RE.sub(" ", segment)
    desc = _ISO_DATE_RE.sub(" ", desc)
    desc = _TR_DATE_RE.sub(" ", desc)
    desc = re.sub(
        r"\b(tarihinde|döneminde|aylık|aylik|ödedim|odedim|harcadım|harcadim|yattı|yatti|"
        r"gitti|biriktirmek|hedefim|yaklaşık|yaklasik|civarında|civarinda)\b",
        " ",
        desc,
        flags=re.IGNORECASE,
    )
    desc = re.sub(r"\s+", " ", desc).strip(" .,-:;")
    if not desc:
        return "Finansal işlem"
    return desc[0].upper() + desc[1:]


def _parse_clarification_currency(answers_text: str) -> str | None:
    for token in re.findall(r"\b(TRY|USD|EUR|TL)\b", answers_text, flags=re.IGNORECASE):
        mapped = _CURRENCY_MAP.get(token.lower())
        if mapped:
            return mapped
    return None


def _parse_clarification_amount(answers_text: str) -> int | None:
    match = _AMOUNT_RE.search(answers_text)
    if not match:
        return None
    minor = _parse_amount_to_minor(match.group(1), bool(match.group(2)))
    return minor if minor > 0 else None


def _handle_extraction(user_content: str) -> dict[str, Any]:
    data_match = _USER_DATA_RE.search(user_content)
    raw_text = data_match.group(1) if data_match else user_content

    answers_match = _CLARIFICATION_RE.search(user_content)
    answers_text = answers_match.group(1) if answers_match else ""
    clarified_currency = _parse_clarification_currency(answers_text)
    clarified_amount = _parse_clarification_amount(answers_text)

    period_match = _META_PERIOD_RE.search(user_content)
    meta_period_start = period_match.group(1) if period_match else None
    curr_match = _META_CURRENCY_RE.search(user_content)
    meta_currency = curr_match.group(1) if curr_match else None

    clauses = _split_clauses(raw_text)
    global_date: str | None = None
    global_period_label: str | None = None
    for clause in clauses:
        d, label = _extract_date(clause)
        if d and global_date is None:
            global_date = d
        if label and global_period_label is None:
            global_period_label = label

    items: list[dict[str, Any]] = []
    for clause in clauses:
        local_date, local_label = _extract_date(clause)
        if local_date:
            global_date = local_date
        if local_label and not global_period_label:
            global_period_label = local_label

        amt_source = _strip_dates(clause)
        amt_match = _AMOUNT_RE.search(amt_source)
        lowered = _fold_tr(clause)
        is_approx = bool(_APPROX_RE.search(clause))

        if amt_match:
            minor = _parse_amount_to_minor(amt_match.group(1), bool(amt_match.group(2)))
            if minor <= 0:
                continue
            raw_cur = amt_match.group(3)
            currency = (
                _CURRENCY_MAP.get(raw_cur.lower()) if raw_cur else (clarified_currency or None)
            )
            # If user explicitly chose TRY/USD/EUR in the UI form metadata, avoid blocking
            # clean budgets that omit currency only when not ambiguous; keep None only if no
            # clarification AND no currency hint was given, OR if approximate phrasing appears.
            if currency is None and meta_currency and not is_approx:
                currency = meta_currency
            kind = _guess_kind(clause)
            desc = _clean_description(clause)
            occurred_date = None if kind == "saving_goal" else (local_date or global_date)
            period_label = local_label or global_period_label
            if (
                occurred_date is None
                and kind != "saving_goal"
                and meta_period_start
                and (not period_label or period_label == "bu ay")
            ):
                occurred_date = meta_period_start
            missing: list[str] = []
            if currency is None:
                missing.append("currency")
            if kind != "saving_goal" and occurred_date is None and not period_label:
                missing.append("occurred_date")
            confidence = "0.78" if (is_approx or missing) else "0.92"
            items.append(
                {
                    "kind": kind,
                    "description": desc[:240],
                    "amount_minor": minor,
                    "currency": currency,
                    "occurred_date": occurred_date,
                    "target_date": None,
                    "period_label": period_label,
                    "suggested_category_slug": _guess_category(desc, kind),
                    "recurrence": "monthly" if "aylık" in lowered or "kira" in lowered else "once",
                    "is_approximate": is_approx,
                    "duplicate_candidate": False,
                    "confidence": confidence,
                    "missing_fields": missing,
                    "source_quote": clause[:400],
                }
            )
        elif _NON_ITEM_REMINDER_RE.search(clause) or (
            any(kw in lowered for kw in _NO_AMOUNT_KEYWORDS) and len(clause.split()) >= 2
        ):
            # Only emit missing-amount item when user clearly mentioned an expense/income phrase.
            if not any(kw in lowered for kw in _NO_AMOUNT_KEYWORDS):
                continue
            kind = _guess_kind(clause)
            desc = _clean_description(clause)
            occurred_date = None if kind == "saving_goal" else (local_date or global_date)
            period_label = local_label or global_period_label
            amount_val = clarified_amount
            currency = clarified_currency or meta_currency
            missing = [] if amount_val is not None else ["amount_minor"]
            if currency is None:
                missing.append("currency")
            items.append(
                {
                    "kind": kind,
                    "description": desc[:240],
                    "amount_minor": amount_val,
                    "currency": currency,
                    "occurred_date": occurred_date,
                    "target_date": None,
                    "period_label": period_label,
                    "suggested_category_slug": _guess_category(desc, kind),
                    "recurrence": "unknown",
                    "is_approximate": False,
                    "duplicate_candidate": False,
                    "confidence": "0.80",
                    "missing_fields": missing,
                    "source_quote": clause[:400],
                }
            )

    return {
        "items": items,
        "clarifications": [],
        "needs_user_clarification": False,
        "prompt_injection_detected": False,
        "summary_note": f"Yerel Türkçe ayrıştırıcı {len(items)} kalem çıkardı.",
    }


def _handle_categorization(user_content: str) -> dict[str, Any]:
    block_m = _TX_ITEMS_RE.search(user_content)
    block = block_m.group(1) if block_m else ""
    assignments: list[dict[str, Any]] = []
    for line in block.splitlines():
        m = _TX_LINE_RE.match(line.strip())
        if not m:
            continue
        item_index = int(m.group(1))
        kind = m.group(2)
        description = m.group(5).strip()
        slug = _guess_category(description, kind)
        if slug == "other":
            assignments.append(
                {
                    "item_index": item_index,
                    "category_slug": "other",
                    "subcategory": None,
                    "reason_tr": "Açıklama standart bir kategoriyle net eşleşmedi.",
                    "confidence": "0.55",
                    "needs_user_review": True,
                }
            )
        else:
            assignments.append(
                {
                    "item_index": item_index,
                    "category_slug": slug,
                    "subcategory": None,
                    "reason_tr": "Türkçe işlem açıklaması anahtar kelime kuralıyla eşleşti.",
                    "confidence": "0.91",
                    "needs_user_review": False,
                }
            )
    return {"assignments": assignments}


def _handle_analysis(user_content: str) -> dict[str, Any]:
    match = _METRICS_RE.search(user_content)
    if not match:
        return {"insights": []}
    m = json.loads(match.group(1))
    currency = str(m.get("currency", "TRY"))
    income = int(m.get("total_income_minor", 0))
    expense = int(m.get("total_expense_minor", 0))
    debt = int(m.get("total_debt_payment_minor", 0))
    net = int(m.get("net_cashflow_minor", 0))
    essential = int(m.get("essential_expense_minor", 0))
    non_essential = int(m.get("non_essential_expense_minor", 0))
    savings_rate = m.get("savings_rate_pct")
    categories = m.get("categories", [])

    insights: list[dict[str, str]] = [
        {
            "id": "insight_balance",
            "metric_id": "net_cashflow_minor",
            "observation_tr": (
                f"Toplam gelir {format_minor_tr(income, currency)}, toplam gider "
                f"{format_minor_tr(expense, currency)} ve borç ödemesi "
                f"{format_minor_tr(debt, currency)} olarak hesaplandı."
            ),
            "interpretation_tr": (
                f"Net nakit akışı {format_minor_tr(net, currency)} "
                + ("ile pozitif dengede." if net >= 0 else "ile negatif görünüyor.")
            ),
        }
    ]
    if categories:
        top = categories[0]
        insights.append(
            {
                "id": "insight_top_category",
                "metric_id": f"category:{top.get('category_slug', 'other')}",
                "observation_tr": (
                    f"En yüksek çıkış kalemi '{top.get('category_name', 'Diğer')}' "
                    f"({format_minor_tr(int(top.get('total_minor', 0)), currency)}, "
                    f"%{top.get('share_of_outflow_pct', '0')})."
                ),
                "interpretation_tr": (
                    "Zorunlu bir kategori olduğundan sabit gider planında korunmalıdır."
                    if top.get("is_essential")
                    else "İsteğe bağlı kategoride bütçe sınırı değerlendirilebilir."
                ),
            }
        )
    if expense > 0:
        insights.append(
            {
                "id": "insight_essential_split",
                "metric_id": "essential_expense_minor",
                "observation_tr": (
                    f"Zorunlu giderler {format_minor_tr(essential, currency)}, "
                    f"isteğe bağlı giderler {format_minor_tr(non_essential, currency)} tutarında."
                ),
                "interpretation_tr": (
                    "Tasarruf aksiyonlarında öncelik isteğe bağlı harcama kalemlerine verilmelidir."
                ),
            }
        )
    if savings_rate is not None:
        insights.append(
            {
                "id": "insight_savings_rate",
                "metric_id": "savings_rate_pct",
                "observation_tr": f"Dönem tasarruf oranı %{savings_rate} olarak hesaplandı.",
                "interpretation_tr": (
                    "Düzenli birikim hedefleriyle uyumlu bir başlangıç alanı mevcut."
                    if Decimal(str(savings_rate)) >= Decimal("15")
                    else "İsteğe bağlı giderlerde küçük ayarlamalarla oran güçlendirilebilir."
                ),
            }
        )
    return {"insights": insights}


def _handle_risk(user_content: str) -> dict[str, Any]:
    match = _METRICS_RE.search(user_content)
    if not match:
        return {"risks": []}
    m = json.loads(match.group(1))
    currency = str(m.get("currency", "TRY"))
    categories = m.get("categories", [])
    expense = int(m.get("total_expense_minor", 0))
    non_essential = int(m.get("non_essential_expense_minor", 0))
    risks: list[dict[str, str]] = []

    if categories:
        top = categories[0]
        share = Decimal(str(top.get("share_of_outflow_pct", "0")))
        if share >= Decimal("40"):
            risks.append(
                {
                    "id": "risk_category_concentration",
                    "severity": "info",
                    "title_tr": f"Kategori yoğunlaşması: {top.get('category_name', 'Diğer')}",
                    "reason_tr": (
                        f"Tek bir kategori toplam çıkışın %{share} payını oluşturuyor "
                        f"({format_minor_tr(int(top.get('total_minor', 0)), currency)})."
                    ),
                    "evidence_metric_id": f"category:{top.get('category_slug', 'other')}",
                }
            )
    if expense > 0:
        disc_pct = (Decimal(non_essential) * Decimal("100")) / Decimal(expense)
        if disc_pct >= Decimal("35"):
            risks.append(
                {
                    "id": "risk_high_discretionary_share",
                    "severity": "low",
                    "title_tr": "Yüksek isteğe bağlı harcama payı",
                    "reason_tr": (
                        "İsteğe bağlı giderler toplam giderin "
                        f"%{disc_pct.quantize(Decimal('0.1'))} seviyesinde bulunuyor."
                    ),
                    "evidence_metric_id": "non_essential_expense_minor",
                }
            )
    return {"risks": risks}


def _handle_savings(user_content: str) -> dict[str, Any]:
    match = _METRICS_RE.search(user_content)
    if not match:
        return {"recommendations": []}
    m = json.loads(match.group(1))
    currency = str(m.get("currency", "TRY"))
    non_essential = int(m.get("non_essential_expense_minor", 0))
    categories = m.get("categories", [])
    goals = m.get("goals", [])
    goal_title = str(goals[0]["title"]) if goals else None

    if non_essential <= 0:
        return {"recommendations": []}

    recs: list[dict[str, Any]] = []
    discretionary = [c for c in categories if not c.get("is_essential")]
    for idx, cat in enumerate(discretionary[:3]):
        cat_minor = int(cat.get("total_minor", 0))
        if cat_minor <= 0:
            continue
        est_saving = min(non_essential, max(100, (cat_minor * 15) // 100))
        cat_name = str(cat.get("category_name", "İsteğe bağlı gider"))
        rationale = (
            f"'{cat_name}' kategorisinde {format_minor_tr(cat_minor, currency)} "
            "harcama tespit edildi."
        )
        if goal_title:
            rationale += f" Bu alandaki planlama '{goal_title}' hedefini destekleyebilir."
        recs.append(
            {
                "id": f"rec_local_{idx + 1}",
                "title_tr": f"{cat_name} için aylık planlama limiti",
                "rationale_tr": rationale,
                "action_tr": (
                    f"Zorunlu ihtiyaçları etkilemeden {cat_name} harcamasında yaklaşık %15 "
                    f"({format_minor_tr(est_saving, currency)}) tasarruf hedefi "
                    "değerlendirilebilir."
                ),
                "priority": "high" if idx == 0 else "medium",
                "difficulty": "easy" if idx == 0 else "moderate",
                "estimated_monthly_impact_minor": est_saving,
                "target_goal_title": goal_title,
            }
        )
    return {"recommendations": recs}


def _handle_critic(user_content: str) -> dict[str, Any]:
    match = _AUDIT_RE.search(user_content)
    if not match:
        return {"decision": "approved", "issues": []}
    package = json.loads(match.group(1))
    det_issues = list(package.get("deterministic_issues", []))
    if det_issues:
        return {"decision": "needs_revision", "issues": det_issues}
    return {"decision": "approved", "issues": []}


class LocalLLMProvider:
    """Zero-API-key deterministic Turkish finance provider implementing LLMProvider."""

    provider_name = "local"

    def resolve_model(self, profile: ModelProfile) -> str:
        _ = profile
        return _LOCAL_MODEL_ID

    async def generate_structured(
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        profile = request.profile
        if profile == "extraction":
            payload = _handle_extraction(request.user_content)
        elif profile == "categorization":
            payload = _handle_categorization(request.user_content)
        elif profile == "analysis":
            payload = _handle_analysis(request.user_content)
        elif profile == "risk":
            payload = _handle_risk(request.user_content)
        elif profile == "savings":
            payload = _handle_savings(request.user_content)
        elif profile == "critic":
            payload = _handle_critic(request.user_content)
        else:
            payload = {}

        validated = response_model.model_validate(payload)
        return LLMResponse(
            data=validated,
            provider=self.provider_name,
            model_id=_LOCAL_MODEL_ID,
            usage=TokenUsage(input_tokens=0, output_tokens=0, total_tokens=0),
            latency_ms=1,
            estimated_cost_usd=Decimal("0"),
            repair_attempted=False,
            attempts=1,
        )
