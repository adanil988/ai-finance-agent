"""Backend dependency container uniting stores, orchestrator, and rate limiter (FAZ 10)."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from app.agents.categorization import CategorizationAgent
from app.agents.extraction import ExtractionAgent
from app.core.config import Settings
from app.finance.csv_importer import CSVImportPreview, CSVImportRecord
from app.llm.base import LLMProvider
from app.llm.factory import create_llm_provider
from app.reports.store import InMemoryReportStore
from app.repositories.analysis_jobs import AnalysisJobStore, InMemoryAnalysisJobStore
from app.repositories.category_overrides import InMemoryCategoryOverrideStore
from app.schemas.finance import (
    BudgetCreate,
    BudgetOut,
    SavingsGoalCreate,
    SavingsGoalOut,
    TransactionCreate,
    TransactionOut,
    TransactionUpdate,
)
from app.security.rate_limit import InMemoryRateLimiter
from app.workflows.nodes import WorkflowNodes
from app.workflows.orchestrator import AnalysisOrchestrator


class InMemoryFinanceStore:
    """User-isolated in-memory store for transactions, budgets, and savings goals."""

    def __init__(self) -> None:
        self._transactions: dict[UUID, TransactionOut] = {}
        self._budgets: dict[UUID, BudgetOut] = {}
        self._goals: dict[UUID, SavingsGoalOut] = {}
        self._previews: dict[tuple[UUID, UUID], CSVImportPreview] = {}
        self._imports: dict[UUID, CSVImportRecord] = {}

    def list_transactions(self, user_id: UUID) -> list[TransactionOut]:
        return sorted(
            [t.model_copy() for t in self._transactions.values() if t.user_id == user_id],
            key=lambda t: t.occurred_at,
            reverse=True,
        )

    def create_transaction(self, user_id: UUID, payload: TransactionCreate) -> TransactionOut:
        now = datetime.now(UTC)
        record = TransactionOut(
            id=uuid4(),
            user_id=user_id,
            account_id=payload.account_id,
            category_id=payload.category_id,
            type=payload.type,
            description=payload.description,
            amount_minor=payload.amount_minor,
            currency=payload.currency,
            occurred_at=payload.occurred_at,
            is_approximate=payload.is_approximate,
            source=payload.source,
            created_at=now,
            updated_at=now,
        )
        self._transactions[record.id] = record
        return record.model_copy()

    def update_transaction(
        self,
        user_id: UUID,
        tx_id: UUID,
        payload: TransactionUpdate,
    ) -> TransactionOut | None:
        existing = self._transactions.get(tx_id)
        if existing is None or existing.user_id != user_id:
            return None
        updates = payload.model_dump(exclude_unset=True)
        updates["updated_at"] = datetime.now(UTC)
        updated = existing.model_copy(update=updates)
        self._transactions[tx_id] = updated
        return updated.model_copy()

    def delete_transaction(self, user_id: UUID, tx_id: UUID) -> bool:
        existing = self._transactions.get(tx_id)
        if existing is None or existing.user_id != user_id:
            return False
        self._transactions.pop(tx_id, None)
        return True

    def list_budgets(self, user_id: UUID) -> list[BudgetOut]:
        return sorted(
            [b.model_copy() for b in self._budgets.values() if b.user_id == user_id],
            key=lambda b: b.period_start,
            reverse=True,
        )

    def create_budget(self, user_id: UUID, payload: BudgetCreate) -> BudgetOut:
        now = datetime.now(UTC)
        record = BudgetOut(
            id=uuid4(),
            user_id=user_id,
            category_id=payload.category_id,
            period_start=payload.period_start,
            period_end=payload.period_end,
            limit_minor=payload.limit_minor,
            currency=payload.currency,
            created_at=now,
            updated_at=now,
        )
        self._budgets[record.id] = record
        return record.model_copy()

    def list_goals(self, user_id: UUID) -> list[SavingsGoalOut]:
        return sorted(
            [g.model_copy() for g in self._goals.values() if g.user_id == user_id],
            key=lambda g: g.created_at,
            reverse=True,
        )

    def create_goal(self, user_id: UUID, payload: SavingsGoalCreate) -> SavingsGoalOut:
        now = datetime.now(UTC)
        record = SavingsGoalOut(
            id=uuid4(),
            user_id=user_id,
            title=payload.title,
            target_minor=payload.target_minor,
            current_minor=payload.current_minor,
            currency=payload.currency,
            target_date=payload.target_date,
            status="active",
            created_at=now,
            updated_at=now,
        )
        self._goals[record.id] = record
        return record.model_copy()

    def save_preview(self, user_id: UUID, preview: CSVImportPreview) -> None:
        self._previews[(user_id, preview.preview_id)] = preview.model_copy(deep=True)

    def get_preview(self, user_id: UUID, preview_id: UUID) -> CSVImportPreview | None:
        preview = self._previews.get((user_id, preview_id))
        return preview.model_copy(deep=True) if preview is not None else None

    def pop_preview(self, user_id: UUID, preview_id: UUID) -> CSVImportPreview | None:
        return self._previews.pop((user_id, preview_id), None)

    def save_import_record(self, record: CSVImportRecord) -> CSVImportRecord:
        self._imports[record.id] = record.model_copy()
        return record.model_copy()

    def list_imports(self, user_id: UUID) -> list[CSVImportRecord]:
        return sorted(
            [i.model_copy() for i in self._imports.values() if i.user_id == user_id],
            key=lambda i: i.created_at,
            reverse=True,
        )

    def existing_signatures(
        self,
        user_id: UUID,
    ) -> set[tuple[date, str, int, str, str]]:
        from app.repositories.category_overrides import normalize_merchant_pattern

        return {
            (
                t.occurred_at.date(),
                normalize_merchant_pattern(t.description),
                t.amount_minor,
                t.currency,
                t.type,
            )
            for t in self._transactions.values()
            if t.user_id == user_id
        }

    def delete_user_data(self, user_id: UUID) -> dict[str, int]:
        tx_ids = [k for k, v in self._transactions.items() if v.user_id == user_id]
        for k in tx_ids:
            self._transactions.pop(k, None)
        b_ids = [k for k, v in self._budgets.items() if v.user_id == user_id]
        for k in b_ids:
            self._budgets.pop(k, None)
        g_ids = [k for k, v in self._goals.items() if v.user_id == user_id]
        for k in g_ids:
            self._goals.pop(k, None)
        p_keys = [pk for pk in self._previews if pk[0] == user_id]
        for pk in p_keys:
            self._previews.pop(pk, None)
        i_ids = [k for k, v in self._imports.items() if v.user_id == user_id]
        for k in i_ids:
            self._imports.pop(k, None)
        return {
            "transactions": len(tx_ids),
            "budgets": len(b_ids),
            "goals": len(g_ids),
            "imports": len(i_ids),
        }


class ServiceContainer:
    """Application-scoped service registry wired into ``app.state.container``."""

    def __init__(
        self,
        settings: Settings,
        *,
        provider: LLMProvider | None = None,
        orchestrator: AnalysisOrchestrator | None = None,
    ) -> None:
        self.settings = settings
        self.override_store = InMemoryCategoryOverrideStore()
        self.finance_store = InMemoryFinanceStore()
        self.report_store = InMemoryReportStore()
        self.job_store: AnalysisJobStore = InMemoryAnalysisJobStore()
        self.rate_limiter = InMemoryRateLimiter()
        self._provider = provider
        self._orchestrator = orchestrator

    def get_orchestrator(self) -> AnalysisOrchestrator:
        if self._orchestrator is not None:
            return self._orchestrator
        provider = self._provider or create_llm_provider(self.settings)
        nodes = WorkflowNodes(
            extraction_agent=ExtractionAgent(provider),
            categorization_agent=CategorizationAgent(
                provider,
                override_store=self.override_store,
                confidence_threshold=self.settings.categorization_confidence_threshold,
            ),
            node_max_retries=1,
        )
        self._orchestrator = AnalysisOrchestrator(nodes, job_store=self.job_store)
        return self._orchestrator

    def get_signing_secret(self) -> str:
        # Never falls back to an empty secret in production.
        return self.settings.api_internal_secret or "dev-ephemeral-signing-key-change-me"
