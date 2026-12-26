"""KVKK data export and account deletion endpoints (FAZ 14)."""

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.v1.deps import get_service_container
from app.core.container import ServiceContainer
from app.security.auth import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/privacy", tags=["privacy"])


@router.get("/export")
async def export_user_data(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> dict[str, Any]:
    """Export all backend records strictly owned by the authenticated user."""
    jobs = await container.job_store.list_jobs(user.user_id)
    overrides = await container.override_store.list_overrides(user.user_id)
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "user_id": str(user.user_id),
        "transactions": [
            t.model_dump(mode="json")
            for t in container.finance_store.list_transactions(user.user_id)
        ],
        "budgets": [
            b.model_dump(mode="json") for b in container.finance_store.list_budgets(user.user_id)
        ],
        "goals": [
            g.model_dump(mode="json") for g in container.finance_store.list_goals(user.user_id)
        ],
        "imports": [
            i.model_dump(mode="json") for i in container.finance_store.list_imports(user.user_id)
        ],
        "reports": [
            r.model_dump(mode="json") for r in container.report_store.list_reports(user.user_id)
        ],
        "category_overrides": [o.model_dump(mode="json") for o in overrides],
        "analysis_jobs": [j.model_dump(mode="json") for j in jobs],
    }


@router.delete("/account")
async def delete_user_account_data(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> dict[str, Any]:
    """Purge all backend data and reports belonging strictly to the authenticated user."""
    finance_counts = container.finance_store.delete_user_data(user.user_id)
    deleted_jobs = await container.job_store.delete_user_jobs(user.user_id)
    deleted_reports = container.report_store.delete_user_reports(user.user_id)
    return {
        "deleted": True,
        "user_id": str(user.user_id),
        "deleted_at": datetime.now(UTC).isoformat(),
        "counts": {
            **finance_counts,
            "analysis_jobs": deleted_jobs,
            "reports": deleted_reports,
        },
    }
