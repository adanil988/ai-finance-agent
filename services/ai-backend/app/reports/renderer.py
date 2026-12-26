"""Deterministic HTML and Turkish-capable PDF report renderer + signed URL tokens (FAZ 13)."""

import hashlib
import hmac
import html
import time
from datetime import date
from pathlib import Path

from fpdf import FPDF
from pydantic import BaseModel, Field

from app.finance.models import FinanceMetrics
from app.workflows.state import (
    STANDARD_DISCLAIMER_TR,
    AnalysisInsight,
    RiskFlag,
    SavingsRecommendation,
)

_UNICODE_FONT_CANDIDATES: tuple[Path, ...] = (
    Path("C:/Windows/Fonts/arial.ttf"),
    Path("C:/Windows/Fonts/segoeui.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
)

_TR_ASCII_FALLBACK = str.maketrans(
    {
        "ğ": "g",
        "Ğ": "G",
        "ü": "u",
        "Ü": "U",
        "ş": "s",
        "Ş": "S",
        "ı": "i",
        "İ": "I",
        "ö": "o",
        "Ö": "O",
        "ç": "c",
        "Ç": "C",
        "₺": "TL",
    }
)


def format_minor_tr(amount_minor: int, currency: str = "TRY") -> str:
    """Format integer minor units as Turkish-readable currency without binary float."""
    sign = "-" if amount_minor < 0 else ""
    abs_val = abs(amount_minor)
    whole = abs_val // 100
    frac = abs_val % 100
    whole_fmt = f"{whole:,}".replace(",", ".")
    return f"{sign}{whole_fmt},{frac:02d} {currency}"


class ReportRenderInput(BaseModel):
    """Verified report payload combining Finance Engine metrics and approved AI outputs."""

    title_tr: str = "Finansal Analiz Raporu"
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    period_start: date | None = None
    period_end: date | None = None
    metrics: FinanceMetrics
    insights: list[AnalysisInsight] = Field(default_factory=list)
    risks: list[RiskFlag] = Field(default_factory=list)
    recommendations: list[SavingsRecommendation] = Field(default_factory=list)
    needs_user_review: bool = False
    ai_label_tr: str = "AI destekli özet — sayısal veriler Finance Engine tarafından doğrulandı"
    disclaimer: str = STANDARD_DISCLAIMER_TR


def render_report_html(data: ReportRenderInput) -> str:
    """Render an XSS-safe deterministic HTML report."""
    esc = html.escape
    period_label = (
        f"{data.period_start.isoformat()} – {data.period_end.isoformat()}"
        if data.period_start and data.period_end
        else "Tüm dönemler"
    )
    m = data.metrics

    category_rows = "".join(
        f"<tr><td>{esc(c.category_name)}</td>"
        f"<td>{esc(format_minor_tr(c.total_minor, m.currency))}</td>"
        f"<td>%{esc(str(c.share_of_outflow_pct))}</td>"
        f"<td>{'Zorunlu' if c.is_essential else 'İsteğe Bağlı'}</td></tr>"
        for c in m.categories
    )
    if not category_rows:
        category_rows = "<tr><td colspan='4'>Kategori verisi bulunmuyor.</td></tr>"

    insights_html = (
        "".join(
            f"<li><strong>{esc(i.observation_tr)}</strong> {esc(i.interpretation_tr)} "
            f"<small>[{esc(i.metric_id)}]</small></li>"
            for i in data.insights
        )
        or "<li>İçgörü bulunmuyor.</li>"
    )

    risks_html = (
        "".join(
            f"<li><strong>[{esc(r.severity.upper())}] {esc(r.title_tr)}:</strong> "
            f"{esc(r.reason_tr)}</li>"
            for r in data.risks
        )
        or "<li>Belirgin risk bulgusu yok.</li>"
    )

    recs_html = (
        "".join(
            f"<li><strong>{esc(rec.title_tr)}</strong> — {esc(rec.action_tr)} "
            f"<em>(Öncelik: {esc(rec.priority)}, Durum: {esc(rec.user_decision)})</em></li>"
            for rec in data.recommendations
        )
        or "<li>Öneri bulunmuyor.</li>"
    )

    review_banner = (
        "<p class='review'>Bu rapor kullanıcı incelemesi gerektiren alanlar içerir.</p>"
        if data.needs_user_review
        else ""
    )

    income_txt = esc(format_minor_tr(m.total_income_minor, m.currency))
    expense_txt = esc(format_minor_tr(m.total_expense_minor, m.currency))
    debt_txt = esc(format_minor_tr(m.total_debt_payment_minor, m.currency))
    net_txt = esc(format_minor_tr(m.net_cashflow_minor, m.currency))

    return (
        "<!doctype html><html lang='tr'><head><meta charset='utf-8'>"
        f"<title>{esc(data.title_tr)}</title>"
        "<style>body{font-family:Arial,sans-serif;color:#0f172a;margin:32px;}"
        "h1,h2{color:#1e3a5f;}table{width:100%;border-collapse:collapse;margin:16px 0;}"
        "th,td{border:1px solid #cbd5e1;padding:8px;text-align:left;}"
        ".cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0;}"
        ".card{border:1px solid #cbd5e1;padding:12px;border-radius:8px;background:#f8fafc;}"
        ".badge{font-size:12px;color:#1d4ed8;margin-bottom:8px;}"
        ".disclaimer{margin-top:24px;padding:12px;background:#fffbeb;border:1px solid #fcd34d;}"
        ".review{padding:10px;background:#fef2f2;border:1px solid #fca5a5;}</style></head><body>"
        f"<h1>{esc(data.title_tr)}</h1>"
        f"<p>Dönem: {esc(period_label)} | Para Birimi: {esc(m.currency)}</p>"
        f"<p class='badge'>{esc(data.ai_label_tr)}</p>{review_banner}"
        "<div class='cards'>"
        f"<div class='card'><div>Toplam Gelir</div><strong>{income_txt}</strong></div>"
        f"<div class='card'><div>Toplam Gider</div><strong>{expense_txt}</strong></div>"
        f"<div class='card'><div>Borç Ödemesi</div><strong>{debt_txt}</strong></div>"
        f"<div class='card'><div>Net Nakit Akışı</div><strong>{net_txt}</strong></div>"
        "</div>"
        "<h2>Kategori Dağılımı (Doğrulanmış Veri)</h2>"
        "<table><thead><tr><th>Kategori</th><th>Tutar</th><th>Pay</th><th>Tür</th></tr></thead>"
        f"<tbody>{category_rows}</tbody></table>"
        f"<h2>AI İçgörüleri</h2><ul>{insights_html}</ul>"
        f"<h2>Risk ve Dikkat Noktaları</h2><ul>{risks_html}</ul>"
        f"<h2>Tasarruf Önerileri</h2><ul>{recs_html}</ul>"
        f"<div class='disclaimer'><strong>Uyarı:</strong> {esc(data.disclaimer)}</div>"
        "</body></html>"
    )


def _find_unicode_font() -> Path | None:
    for candidate in _UNICODE_FONT_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def render_report_pdf(data: ReportRenderInput) -> bytes:
    """Render a deterministic PDF document supporting Turkish characters when TTF is available."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    font_path = _find_unicode_font()
    use_unicode = font_path is not None
    if font_path is not None:
        pdf.add_font("TRFont", style="", fname=str(font_path))
        family = "TRFont"
    else:
        family = "Helvetica"

    def safe(text: str) -> str:
        return text if use_unicode else text.translate(_TR_ASCII_FALLBACK)

    m = data.metrics
    period_label = (
        f"{data.period_start.isoformat()} - {data.period_end.isoformat()}"
        if data.period_start and data.period_end
        else "Tüm dönemler"
    )

    pdf.set_font(family, size=18)
    pdf.set_text_color(30, 58, 95)
    pdf.cell(0, 12, text=safe(data.title_tr), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font(family, size=10)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(
        0,
        7,
        text=safe(f"Dönem: {period_label} | Para Birimi: {m.currency}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(0, 7, text=safe(data.ai_label_tr), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font(family, size=12)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, text=safe("Özet Göstergeler (Finance Engine)"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(family, size=10)
    for label, value in (
        ("Toplam Gelir", format_minor_tr(m.total_income_minor, m.currency)),
        ("Toplam Gider", format_minor_tr(m.total_expense_minor, m.currency)),
        ("Borç Ödemesi", format_minor_tr(m.total_debt_payment_minor, m.currency)),
        ("Tasarruf", format_minor_tr(m.total_saving_minor, m.currency)),
        ("Net Nakit Akışı", format_minor_tr(m.net_cashflow_minor, m.currency)),
    ):
        pdf.cell(70, 7, text=safe(label))
        pdf.cell(0, 7, text=safe(value), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_font(family, size=12)
    pdf.cell(0, 8, text=safe("Kategori Dağılımı"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(family, size=10)
    if m.categories:
        for cat in m.categories:
            line = (
                f"- {cat.category_name}: {format_minor_tr(cat.total_minor, m.currency)} "
                f"(%{cat.share_of_outflow_pct})"
            )
            pdf.multi_cell(0, 6, text=safe(line), new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, text=safe("Kategori verisi bulunmuyor."), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_font(family, size=12)
    pdf.cell(0, 8, text=safe("AI İçgörüleri"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(family, size=10)
    for insight in data.insights:
        pdf.multi_cell(
            0,
            6,
            text=safe(f"- {insight.observation_tr} {insight.interpretation_tr}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    if not data.insights:
        pdf.cell(0, 6, text=safe("İçgörü bulunmuyor."), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(3)
    pdf.set_font(family, size=12)
    pdf.cell(0, 8, text=safe("Risk ve Dikkat Noktaları"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(family, size=10)
    for risk in data.risks:
        pdf.multi_cell(
            0,
            6,
            text=safe(f"- [{risk.severity.upper()}] {risk.title_tr}: {risk.reason_tr}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    if not data.risks:
        pdf.cell(0, 6, text=safe("Belirgin risk bulgusu yok."), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(3)
    pdf.set_font(family, size=12)
    pdf.cell(0, 8, text=safe("Tasarruf Önerileri"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(family, size=10)
    for rec in data.recommendations:
        pdf.multi_cell(
            0,
            6,
            text=safe(f"- {rec.title_tr}: {rec.action_tr} (Durum: {rec.user_decision})"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    if not data.recommendations:
        pdf.cell(0, 6, text=safe("Öneri bulunmuyor."), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font(family, size=9)
    pdf.set_text_color(120, 53, 15)
    pdf.multi_cell(0, 6, text=safe(f"Uyarı: {data.disclaimer}"), new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


def create_signed_download_token(
    *,
    report_id: str,
    user_id: str,
    secret: str,
    ttl_seconds: int = 300,
) -> tuple[str, int]:
    """Generate a short-lived HMAC-SHA256 signed download token bound to user and report."""
    expires_at = int(time.time()) + ttl_seconds
    payload = f"{report_id}:{user_id}:{expires_at}".encode()
    signature = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return f"{expires_at}.{signature}", expires_at


def verify_signed_download_token(
    *,
    token: str,
    report_id: str,
    user_id: str,
    secret: str,
) -> bool:
    """Validate expiration and HMAC signature in constant time."""
    if "." not in token or not secret:
        return False
    exp_str, provided_sig = token.split(".", 1)
    try:
        expires_at = int(exp_str)
    except ValueError:
        return False
    if expires_at < int(time.time()):
        return False
    payload = f"{report_id}:{user_id}:{expires_at}".encode()
    expected_sig = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided_sig, expected_sig)
