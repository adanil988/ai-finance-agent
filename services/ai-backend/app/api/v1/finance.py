"""Core finance CRUD and deterministic dashboard summary endpoints (FAZ 10)."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.v1.deps import get_service_container
from app.core.container import ServiceContainer
from app.finance.engine import compute_finance_metrics
from app.finance.models import (
    BudgetInput,
    FinanceMetrics,
    FinanceTransactionInput,
    SavingsGoalInput,
)
from app.schemas.finance import (
    BudgetCreate,
    BudgetOut,
    SavingsGoalCreate,
    SavingsGoalOut,
    TransactionCreate,
    TransactionOut,
    TransactionUpdate,
)
from app.security.auth import AuthenticatedUser, get_current_user

router = APIRouter(tags=["finance"])


@router.get("/transactions", response_model=list[TransactionOut])
async def list_transactions(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> list[TransactionOut]:
    return container.finance_store.list_transactions(user.user_id)


@router.post("/transactions", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    payload: TransactionCreate,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> TransactionOut:
    return container.finance_store.create_transaction(user.user_id, payload)


@router.patch("/transactions/{tx_id}", response_model=TransactionOut)
async def update_transaction(
    tx_id: UUID,
    payload: TransactionUpdate,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> TransactionOut:
    updated = container.finance_store.update_transaction(user.user_id, tx_id, payload)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="İşlem bulunamadı.")
    return updated


@router.delete("/transactions/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    tx_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> Response:
    deleted = container.finance_store.delete_transaction(user.user_id, tx_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="İşlem bulunamadı.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/budgets", response_model=list[BudgetOut])
async def list_budgets(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> list[BudgetOut]:
    return container.finance_store.list_budgets(user.user_id)


@router.post("/budgets", response_model=BudgetOut, status_code=status.HTTP_201_CREATED)
async def create_budget(
    payload: BudgetCreate,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> BudgetOut:
    return container.finance_store.create_budget(user.user_id, payload)


@router.get("/goals", response_model=list[SavingsGoalOut])
async def list_goals(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> list[SavingsGoalOut]:
    return container.finance_store.list_goals(user.user_id)


@router.post("/goals", response_model=SavingsGoalOut, status_code=status.HTTP_201_CREATED)
async def create_goal(
    payload: SavingsGoalCreate,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> SavingsGoalOut:
    return container.finance_store.create_goal(user.user_id, payload)


@router.get("/dashboard/summary", response_model=FinanceMetrics)
async def dashboard_summary(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
    currency: str = "TRY",
    period_start: date | None = None,
    period_end: date | None = None,
) -> FinanceMetrics:
    """Return deterministic Finance Engine summary metrics for the authenticated user."""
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
    budgets = [
        BudgetInput(
            id=str(b.id),
            limit_minor=b.limit_minor,
            currency=b.currency,
            period_start=b.period_start,
            period_end=b.period_end,
        )
        for b in container.finance_store.list_budgets(user.user_id)
    ]
    goals = [
        SavingsGoalInput(
            id=str(g.id),
            title=g.title,
            target_minor=g.target_minor,
            current_minor=g.current_minor,
            currency=g.currency,
            target_date=g.target_date,
        )
        for g in container.finance_store.list_goals(user.user_id)
    ]
    return compute_finance_metrics(
        txs,
        currency=currency.upper(),
        budgets=budgets,
        goals=goals,
        period_start=period_start,
        period_end=period_end,
    )
