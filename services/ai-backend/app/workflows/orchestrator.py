"""LangGraph StateGraph orchestrator with checkpointing and idempotency (FAZ 8)."""

import logging
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.finance.categories import CategoryDictionaryEntry
from app.finance.models import BudgetInput, FinanceTransactionInput, SavingsGoalInput
from app.repositories.analysis_jobs import AnalysisJobStore, InMemoryAnalysisJobStore
from app.workflows.nodes import WorkflowNodes
from app.workflows.state import AnalysisState, InputType, RecommendationDecision

logger = logging.getLogger(__name__)


class OrchestratorRunRequest(BaseModel):
    """Input payload for starting a new LangGraph analysis workflow."""

    user_id: UUID
    raw_text: str = Field(default="", max_length=12_000)
    job_id: UUID | None = None
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    input_type: InputType = "free_text"
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    period_start: date | None = None
    period_end: date | None = None
    user_timezone: str = Field(default="Europe/Istanbul", min_length=1, max_length=64)
    reference_date: date | None = None
    available_categories: list[CategoryDictionaryEntry] = Field(default_factory=list)
    existing_budgets: list[BudgetInput] = Field(default_factory=list)
    existing_goals: list[SavingsGoalInput] = Field(default_factory=list)
    previous_period_transactions: list[FinanceTransactionInput] = Field(default_factory=list)


class OrchestratorResult(BaseModel):
    """Result envelope returned when starting or resuming a workflow."""

    state: AnalysisState
    deduplicated: bool = False


def _route_after_extraction(state: AnalysisState) -> str:
    if state.status == "failed":
        return "failure"
    if state.needs_user_clarification:
        return "clarification_pause"
    return "categorization"


def _route_or_fail(next_node: str) -> Any:
    def _router(state: AnalysisState) -> str:
        return "failure" if state.status == "failed" else next_node

    return _router


def _route_after_critic(state: AnalysisState) -> str:
    if state.status == "failed":
        return "failure"
    if state.critic_status == "needs_revision" and state.revision_count < state.max_revisions:
        return "revision"
    if state.critic_status == "needs_user_clarification":
        return "clarification_pause"
    return "report"


def build_analysis_graph(
    nodes: WorkflowNodes,
    *,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
) -> Any:
    """Compile the deterministic LangGraph StateGraph for AI Finance Agent."""
    graph = StateGraph(AnalysisState)

    graph.add_node("extraction", nodes.extraction_node)
    graph.add_node("clarification_pause", nodes.clarification_pause_node)
    graph.add_node("categorization", nodes.categorization_node)
    graph.add_node("finance_engine", nodes.finance_engine_node)
    graph.add_node("analysis", nodes.analysis_node)
    graph.add_node("risk", nodes.risk_node)
    graph.add_node("savings", nodes.savings_node)
    graph.add_node("critic", nodes.critic_node)
    graph.add_node("revision", nodes.revision_node)
    graph.add_node("report", nodes.report_node)
    graph.add_node("failure", nodes.failure_node)

    graph.add_edge(START, "extraction")
    graph.add_conditional_edges(
        "extraction",
        _route_after_extraction,
        {
            "failure": "failure",
            "clarification_pause": "clarification_pause",
            "categorization": "categorization",
        },
    )
    graph.add_edge("clarification_pause", END)

    graph.add_conditional_edges(
        "categorization",
        _route_or_fail("finance_engine"),
        {"failure": "failure", "finance_engine": "finance_engine"},
    )
    graph.add_conditional_edges(
        "finance_engine",
        _route_or_fail("analysis"),
        {"failure": "failure", "analysis": "analysis"},
    )
    graph.add_conditional_edges(
        "analysis",
        _route_or_fail("risk"),
        {"failure": "failure", "risk": "risk"},
    )
    graph.add_conditional_edges(
        "risk",
        _route_or_fail("savings"),
        {"failure": "failure", "savings": "savings"},
    )
    graph.add_conditional_edges(
        "savings",
        _route_or_fail("critic"),
        {"failure": "failure", "critic": "critic"},
    )
    graph.add_conditional_edges(
        "critic",
        _route_after_critic,
        {
            "failure": "failure",
            "revision": "revision",
            "clarification_pause": "clarification_pause",
            "report": "report",
        },
    )
    graph.add_edge("revision", "analysis")
    graph.add_edge("report", END)
    graph.add_edge("failure", END)

    saver = checkpointer if checkpointer is not None else MemorySaver()
    return graph.compile(checkpointer=saver)


class AnalysisOrchestrator:
    """High-level coordinator enforcing idempotency, ownership checks, and checkpointing."""

    def __init__(
        self,
        nodes: WorkflowNodes,
        *,
        job_store: AnalysisJobStore | None = None,
        checkpointer: BaseCheckpointSaver[Any] | None = None,
    ) -> None:
        self._nodes = nodes
        self._job_store: AnalysisJobStore = (
            job_store if job_store is not None else InMemoryAnalysisJobStore()
        )
        self._checkpointer: BaseCheckpointSaver[Any] = (
            checkpointer if checkpointer is not None else MemorySaver()
        )
        self._graph = build_analysis_graph(nodes, checkpointer=self._checkpointer)

    def _config(self, job_id: UUID) -> dict[str, Any]:
        return {"configurable": {"thread_id": str(job_id)}}

    async def start_analysis(self, request: OrchestratorRunRequest) -> OrchestratorResult:
        """Start a new analysis job or return the existing one for duplicate idempotency keys."""
        if request.idempotency_key is not None:
            existing = await self._job_store.get_by_idempotency_key(
                request.user_id,
                request.idempotency_key,
            )
            if existing is not None:
                logger.info(
                    "workflow_deduplicated job_id=%s user_id=%s",
                    existing.job_id,
                    request.user_id,
                )
                return OrchestratorResult(state=existing, deduplicated=True)

        job_id = request.job_id or uuid4()
        initial_state = AnalysisState(
            job_id=job_id,
            user_id=request.user_id,
            idempotency_key=request.idempotency_key,
            input_type=request.input_type,
            period_start=request.period_start,
            period_end=request.period_end,
            currency=request.currency,
            user_timezone=request.user_timezone,
            reference_date=request.reference_date,
            raw_text=request.raw_text,
            available_categories=request.available_categories,
            existing_budgets=request.existing_budgets,
            existing_goals=request.existing_goals,
            previous_period_transactions=request.previous_period_transactions,
            status="running",
            started_at=datetime.now(UTC),
        )
        await self._job_store.save_job(initial_state)

        final_raw = await self._graph.ainvoke(initial_state, config=self._config(job_id))
        final_state = AnalysisState.model_validate(final_raw)
        await self._job_store.save_job(final_state)
        logger.info(
            "workflow_finished job_id=%s status=%s latency_ms=%d tokens=%d",
            final_state.job_id,
            final_state.status,
            final_state.total_latency_ms,
            final_state.total_tokens,
        )
        return OrchestratorResult(state=final_state, deduplicated=False)

    async def resume_with_clarifications(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        answers: dict[str, str],
    ) -> OrchestratorResult:
        """Resume a paused ``needs_input`` job after verifying user ownership."""
        existing = await self._job_store.get_job(job_id, user_id)
        if existing is None:
            raise LookupError("Analiz işi bulunamadı.")
        if existing.status != "needs_input":
            raise ValueError(f"'{existing.status}' durumundaki analiz işi devam ettirilemez.")

        merged_answers = {**existing.clarification_answers, **answers}
        resumed_state = existing.model_copy(
            update={
                "clarification_answers": merged_answers,
                "clarifications": [],
                "needs_user_clarification": False,
                "status": "running",
                "failed_node": None,
            }
        )
        await self._job_store.save_job(resumed_state)

        final_raw = await self._graph.ainvoke(resumed_state, config=self._config(job_id))
        final_state = AnalysisState.model_validate(final_raw)
        await self._job_store.save_job(final_state)
        return OrchestratorResult(state=final_state, deduplicated=False)

    async def get_job(self, *, job_id: UUID, user_id: UUID) -> AnalysisState | None:
        """Return job state strictly scoped to user_id."""
        return await self._job_store.get_job(job_id, user_id)

    async def list_jobs(self, *, user_id: UUID) -> list[AnalysisState]:
        """List all jobs strictly owned by user_id."""
        return await self._job_store.list_jobs(user_id)

    async def delete_user_jobs(self, *, user_id: UUID) -> int:
        """Delete all jobs owned by user_id (privacy/account deletion)."""
        return await self._job_store.delete_user_jobs(user_id)

    async def update_recommendation_decision(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        recommendation_id: str,
        decision: RecommendationDecision,
    ) -> AnalysisState:
        """Persist user accept/reject/defer decision on a specific recommendation."""
        existing = await self._job_store.get_job(job_id, user_id)
        if existing is None:
            raise LookupError("Analiz işi bulunamadı.")

        found = False
        updated_recs = []
        for rec in existing.recommendations:
            if rec.id == recommendation_id:
                updated_recs.append(rec.model_copy(update={"user_decision": decision}))
                found = True
            else:
                updated_recs.append(rec)

        if not found:
            raise LookupError("Öneri bulunamadı.")

        updated_state = existing.model_copy(update={"recommendations": updated_recs})
        return await self._job_store.save_job(updated_state)

    async def cancel_job(self, *, job_id: UUID, user_id: UUID) -> AnalysisState:
        """Cancel a queued or needs_input job strictly owned by user_id."""
        existing = await self._job_store.get_job(job_id, user_id)
        if existing is None:
            raise LookupError("Analiz işi bulunamadı.")
        if existing.status not in ("queued", "needs_input"):
            raise ValueError(f"'{existing.status}' durumundaki analiz işi iptal edilemez.")

        cancelled = existing.model_copy(
            update={
                "status": "cancelled",
                "completed_at": datetime.now(UTC),
            }
        )
        return await self._job_store.save_job(cancelled)

    def get_checkpoint_state(self, job_id: UUID) -> Any:
        """Return the latest LangGraph checkpoint snapshot for thread_id=str(job_id)."""
        return self._graph.get_state(self._config(job_id))
