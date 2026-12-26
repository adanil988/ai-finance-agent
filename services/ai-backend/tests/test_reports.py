"""Tests for deterministic HTML/PDF reporting and signed download tokens (FAZ 13)."""

from datetime import UTC, date, datetime
from uuid import uuid4

from app.finance import FinanceTransactionInput, compute_finance_metrics
from app.reports import (
    InMemoryReportStore,
    ReportRenderInput,
    create_signed_download_token,
    format_minor_tr,
    render_report_html,
    render_report_pdf,
    verify_signed_download_token,
)
from app.workflows.state import (
    STANDARD_DISCLAIMER_TR,
    AnalysisInsight,
    RiskFlag,
    SavingsRecommendation,
)


def _make_render_input() -> ReportRenderInput:
    metrics = compute_finance_metrics(
        [
            FinanceTransactionInput(
                id="1",
                type="income",
                amount_minor=5_200_000,
                currency="TRY",
                category_slug="salary_income",
                category_name="Maaş / Düzenli Gelir",
                occurred_at=datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
            ),
            FinanceTransactionInput(
                id="2",
                type="expense",
                amount_minor=1_500_000,
                currency="TRY",
                category_slug="housing",
                category_name="Konut / Kira",
                occurred_at=datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
                is_essential=True,
            ),
        ],
        currency="TRY",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
    )
    return ReportRenderInput(
        title_tr="Aralık 2026 Finansal Özet — Öğrenci & Şehir",
        currency="TRY",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        metrics=metrics,
        insights=[
            AnalysisInsight(
                id="i1",
                metric_id="net_cashflow_minor",
                observation_tr="Net akış 37.000,00 TRY olarak gerçekleşti.",
                interpretation_tr="<script>alert(1)</script> güvenli kaçış testi.",
            )
        ],
        risks=[
            RiskFlag(
                id="r1",
                severity="info",
                title_tr="Bilgilendirme",
                reason_tr="Örnek risk açıklaması.",
                evidence_metric_id="net_cashflow_minor",
            )
        ],
        recommendations=[
            SavingsRecommendation(
                id="rec1",
                title_tr="Bütçe takibi",
                rationale_tr="Düzenli takip farkındalık artırır.",
                action_tr="Haftalık harcama gözden geçirmesi yapılabilir.",
                priority="medium",
                difficulty="easy",
            )
        ],
    )


def test_html_report_escapes_xss_and_includes_disclaimer() -> None:
    data = _make_render_input()
    html_out = render_report_html(data)
    assert "<script>" not in html_out
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_out
    assert format_minor_tr(5_200_000, "TRY") == "52.000,00 TRY"
    assert "52.000,00 TRY" in html_out
    assert STANDARD_DISCLAIMER_TR in html_out


def test_pdf_report_generates_valid_pdf_bytes_and_user_isolated_store() -> None:
    data = _make_render_input()
    pdf_bytes = render_report_pdf(data)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 500

    store = InMemoryReportStore()
    user_a = uuid4()
    user_b = uuid4()
    rec = store.save_report(
        user_id=user_a,
        job_id=None,
        title_tr=data.title_tr,
        currency="TRY",
        period_start=data.period_start,
        period_end=data.period_end,
        pdf_bytes=pdf_bytes,
    )
    assert store.get_report(rec.id, user_a) is not None
    assert store.get_report(rec.id, user_b) is None
    assert store.delete_user_reports(user_a) == 1
    assert store.get_report(rec.id, user_a) is None


def test_signed_download_token_verification_and_expiry() -> None:
    signing_key = uuid4().hex
    token, _ = create_signed_download_token(
        report_id="rep-1",
        user_id="user-1",
        secret=signing_key,
        ttl_seconds=60,
    )
    assert verify_signed_download_token(
        token=token, report_id="rep-1", user_id="user-1", secret=signing_key
    )
    assert not verify_signed_download_token(
        token=token, report_id="rep-1", user_id="user-2", secret=signing_key
    )
    expired, _ = create_signed_download_token(
        report_id="rep-1",
        user_id="user-1",
        secret=signing_key,
        ttl_seconds=-1,
    )
    assert not verify_signed_download_token(
        token=expired, report_id="rep-1", user_id="user-1", secret=signing_key
    )
