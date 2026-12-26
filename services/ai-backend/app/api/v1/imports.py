"""Two-phase CSV import endpoints (preview + user-confirmed commit) (FAZ 12)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.v1.deps import get_service_container
from app.core.container import ServiceContainer
from app.finance.csv_importer import (
    ColumnMapping,
    CSVImportPreview,
    CSVImportRecord,
    build_commit_transactions,
    preview_csv_import,
)
from app.schemas.finance import TransactionCreate
from app.security.auth import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/imports", tags=["imports"])


class CSVPreviewRequest(BaseModel):
    """Text-based CSV preview request (capped at 4 MB inside importer)."""

    filename: str = Field(min_length=1, max_length=200)
    csv_text: str = Field(min_length=1)
    mapping: ColumnMapping


class CSVCommitRequest(BaseModel):
    """Explicit confirmation payload to persist previously previewed rows."""

    preview_id: UUID
    confirmed: bool


class CSVCommitResponse(BaseModel):
    """Summary returned after confirmed import commit."""

    record: CSVImportRecord
    imported_count: int


@router.post("/preview", response_model=CSVImportPreview)
async def preview_csv(
    payload: CSVPreviewRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> CSVImportPreview:
    """Validate and preview CSV rows without writing transactions."""
    try:
        preview = preview_csv_import(
            payload.csv_text,
            filename=payload.filename,
            mapping=payload.mapping,
            existing_signatures=container.finance_store.existing_signatures(user.user_id),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    container.finance_store.save_preview(user.user_id, preview)
    return preview


@router.post("/commit", response_model=CSVCommitResponse)
async def commit_csv(
    payload: CSVCommitRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> CSVCommitResponse:
    """Commit non-duplicate valid rows ONLY after explicit user confirmation."""
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Kullanıcı onayı olmadan CSV kayıtları içe aktarılamaz.",
        )

    preview = container.finance_store.pop_preview(user.user_id, payload.preview_id)
    if preview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CSV önizleme kaydı bulunamadı.",
        )

    tx_dicts = build_commit_transactions(preview, confirmed=True)
    for item in tx_dicts:
        container.finance_store.create_transaction(
            user.user_id,
            TransactionCreate.model_validate(item),
        )

    record = container.finance_store.save_import_record(
        CSVImportRecord(
            user_id=user.user_id,
            filename=preview.filename,
            row_count=preview.total_rows,
            imported_count=len(tx_dicts),
            duplicate_count=preview.duplicate_count,
            error_count=preview.error_count,
            status="committed",
        )
    )
    return CSVCommitResponse(record=record, imported_count=len(tx_dicts))


@router.get("", response_model=list[CSVImportRecord])
async def list_imports(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> list[CSVImportRecord]:
    return container.finance_store.list_imports(user.user_id)
