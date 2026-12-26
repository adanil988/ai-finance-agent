"""PDF report generation and authorized signed download endpoints (FAZ 13)."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from app.api.v1.deps import get_service_container
from app.core.container import ServiceContainer
from app.finance.engine import compute_finance_metrics
from app.finance.models import FinanceTransactionInput
from app.reports.renderer import (
    ReportRenderInput,
    create_signed_download_token,
    render_report_pdf,
    verify_signed_download_token,
)
from app.reports.store import ReportRecord
from app.security.auth import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/reports", tags=["reports"])


class CreateReportRequest(BaseModel):
    """Request to build a deterministic PDF report from an analysis job or transactions."""

    job_id: UUID | None = None
    title_tr: str = Field(default="Finansal Analiz Raporu", min_length=1, max_length=160)
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    period_start: date | None = None
    period_end: date | None = None


class CreateReportResponse(BaseModel):
    """Report metadata plus short-lived signed download URL path."""

    report: ReportRecord
    download_url: str
    expires_at: int


@router.get("", response_model=list[ReportRecord])
async def list_reports(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> list[ReportRecord]:
    return container.report_store.list_reports(user.user_id)


@router.post("", response_model=CreateReportResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    payload: CreateReportRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> CreateReportResponse:
    insights = []
    risks = []
    recommendations = []
    needs_review = False

    if payload.job_id is not None:
        job = await container.job_store.get_job(payload.job_id, user.user_id)
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Analiz işi bulunamadı.",
            )
        if job.metrics is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Rapor üretmek için tamamlanmış analiz metrikleri gereklidir.",
            )
        metrics = job.metrics
        insights = job.insights
        risks = job.risks
        recommendations = job.recommendations
        needs_review = job.needs_user_review
    else:
        txs = [
            FinanceTransactionInput(
                id=str(t.id),
                type=t.type,
                amount_minor=t.amount_minor,
                currency=t.currency,
                category_slug="other",
                category_name="Diğer",
                occurred_at=t.occurred_at,
                is_approximate=t.is_approximate,
            )
            for t in container.finance_store.list_transactions(user.user_id)
        ]
        metrics = compute_finance_metrics(
            txs,
            currency=payload.currency,
            period_start=payload.period_start,
            period_end=payload.period_end,
        )

    render_input = ReportRenderInput(
        title_tr=payload.title_tr,
        currency=metrics.currency,
        period_start=payload.period_start or metrics.period_start,
        period_end=payload.period_end or metrics.period_end,
        metrics=metrics,
        insights=insights,
        risks=risks,
        recommendations=recommendations,
        needs_user_review=needs_review,
    )
    pdf_bytes = render_report_pdf(render_input)
    record = container.report_store.save_report(
        user_id=user.user_id,
        job_id=payload.job_id,
        title_tr=render_input.title_tr,
        currency=render_input.currency,
        period_start=render_input.period_start,
        period_end=render_input.period_end,
        pdf_bytes=pdf_bytes,
    )
    token, expires_at = create_signed_download_token(
        report_id=str(record.id),
        user_id=str(user.user_id),
        secret=container.get_signing_secret(),
        ttl_seconds=300,
    )
    return CreateReportResponse(
        report=record,
        download_url=f"/api/v1/reports/{record.id}/download?token={token}",
        expires_at=expires_at,
    )


@router.get("/{report_id}/download")
async def download_report(
    report_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
    token: str | None = Query(default=None),
) -> Response:
    """Download PDF only for the authenticated owner (optionally enforcing signed token)."""
    if token is not None and not verify_signed_download_token(
        token=token,
        report_id=str(report_id),
        user_id=str(user.user_id),
        secret=container.get_signing_secret(),
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="İndirme bağlantısı geçersiz veya süresi dolmuş.",
        )

    found = container.report_store.get_report(report_id, user.user_id)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rapor bulunamadı.")
    record, pdf_bytes = found
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="rapor-{record.id}.pdf"',
            "Cache-Control": "no-store",
        },
    )
