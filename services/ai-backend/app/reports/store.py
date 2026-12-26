"""User-isolated report metadata and artifact store (FAZ 13)."""

import hashlib
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ReportRecord(BaseModel):
    """Metadata stored for a generated PDF report."""

    id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    job_id: UUID | None = None
    title_tr: str
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    period_start: date | None = None
    period_end: date | None = None
    storage_path: str
    sha256_hash: str = Field(min_length=64, max_length=64)
    size_bytes: int = Field(ge=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class InMemoryReportStore:
    """User-isolated report metadata and PDF bytes store."""

    def __init__(self) -> None:
        self._meta: dict[UUID, ReportRecord] = {}
        self._blobs: dict[UUID, bytes] = {}

    def save_report(
        self,
        *,
        user_id: UUID,
        job_id: UUID | None,
        title_tr: str,
        currency: str,
        period_start: date | None,
        period_end: date | None,
        pdf_bytes: bytes,
    ) -> ReportRecord:
        report_id = uuid4()
        sha = hashlib.sha256(pdf_bytes).hexdigest()
        record = ReportRecord(
            id=report_id,
            user_id=user_id,
            job_id=job_id,
            title_tr=title_tr,
            currency=currency,
            period_start=period_start,
            period_end=period_end,
            storage_path=f"{user_id}/{report_id}.pdf",
            sha256_hash=sha,
            size_bytes=len(pdf_bytes),
        )
        self._meta[report_id] = record
        self._blobs[report_id] = pdf_bytes
        return record.model_copy()

    def list_reports(self, user_id: UUID) -> list[ReportRecord]:
        return sorted(
            [r.model_copy() for r in self._meta.values() if r.user_id == user_id],
            key=lambda r: r.created_at,
            reverse=True,
        )

    def get_report(self, report_id: UUID, user_id: UUID) -> tuple[ReportRecord, bytes] | None:
        record = self._meta.get(report_id)
        if record is None or record.user_id != user_id:
            return None
        return record.model_copy(), self._blobs[report_id]

    def delete_user_reports(self, user_id: UUID) -> int:
        target_ids = [rid for rid, rec in self._meta.items() if rec.user_id == user_id]
        for rid in target_ids:
            self._meta.pop(rid, None)
            self._blobs.pop(rid, None)
        return len(target_ids)
