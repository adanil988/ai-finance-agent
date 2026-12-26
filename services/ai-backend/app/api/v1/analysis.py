"""Analysis job orchestration endpoints (FAZ 10)."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.v1.deps import enforce_rate_limit, get_service_container
from app.core.container import ServiceContainer
from app.llm.errors import LLMConfigurationError
from app.security.auth import AuthenticatedUser, get_current_user
from app.workflows.orchestrator import OrchestratorRunRequest
from app.workflows.state import AnalysisState, RecommendationDecision

router = APIRouter(prefix="/analysis", tags=["analysis"])


class StartAnalysisRequest(BaseModel):
    """Client payload for initiating a multi-agent finance analysis."""

    text: str = Field(max_length=12_000)
    period_start: date | None = None
    period_end: date | None = None
    currency: str = Field(default="TRY", pattern=r"^[A-Z]{3}$")
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    save_extracted_transactions: bool = False
    run_async: bool = False


class StartAnalysisResponse(BaseModel):
    """Acknowledgement returned after queuing or completing an analysis job."""

    job_id: UUID
    status: str
    deduplicated: bool = False
    message: str
    state: AnalysisState | None = None


class ClarificationsRequest(BaseModel):
    """User answers submitted to resume a paused ``needs_input`` job."""

    answers: dict[str, str] = Field(min_length=1, max_length=20)


class RecommendationDecisionRequest(BaseModel):
    """User accept/reject/defer decision for a savings recommendation."""

    decision: RecommendationDecision


async def _run_job_background(
    container: ServiceContainer,
    request_model: OrchestratorRunRequest,
) -> None:
    try:
        orchestrator = container.get_orchestrator()
        await orchestrator.start_analysis(request_model)
    except Exception:
        # Errors are captured safely inside AnalysisState by WorkflowNodes.
        return


@router.post(
    "",
    response_model=StartAnalysisResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(enforce_rate_limit(scope="analysis", limit=15, window_seconds=60))],
)
async def start_analysis(
    payload: StartAnalysisRequest,
    background_tasks: BackgroundTasks,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> StartAnalysisResponse:
    """Start a new multi-agent analysis scoped strictly to the authenticated user."""
    try:
        orchestrator = container.get_orchestrator()
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.safe_message,
        ) from exc

    orch_request = OrchestratorRunRequest(
        user_id=user.user_id,
        raw_text=payload.text,
        idempotency_key=payload.idempotency_key,
        currency=payload.currency,
        period_start=payload.period_start,
        period_end=payload.period_end,
    )

    if payload.run_async:
        if payload.idempotency_key:
            existing = await container.job_store.get_by_idempotency_key(
                user.user_id,
                payload.idempotency_key,
            )
            if existing is not None:
                return StartAnalysisResponse(
                    job_id=existing.job_id,
                    status=existing.status,
                    deduplicated=True,
                    message="Mevcut analiz işi döndürüldü.",
                )
        from uuid import uuid4

        queued_state = AnalysisState(
            job_id=uuid4(),
            user_id=user.user_id,
            idempotency_key=payload.idempotency_key,
            currency=payload.currency,
            period_start=payload.period_start,
            period_end=payload.period_end,
            raw_text=payload.text,
            status="queued",
        )
        await container.job_store.save_job(queued_state)
        background_tasks.add_task(
            _run_job_background,
            container,
            orch_request.model_copy(update={"job_id": queued_state.job_id}),
        )
        return StartAnalysisResponse(
            job_id=queued_state.job_id,
            status="queued",
            deduplicated=False,
            message="Analiz sıraya alındı.",
        )

    result = await orchestrator.start_analysis(orch_request)
    msg = (
        "Mevcut analiz işi döndürüldü." if result.deduplicated else "Analiz iş akışı çalıştırıldı."
    )
    return StartAnalysisResponse(
        job_id=result.state.job_id,
        status=result.state.status,
        deduplicated=result.deduplicated,
        message=msg,
        state=result.state,
    )


@router.get("", response_model=list[AnalysisState])
async def list_analyses(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> list[AnalysisState]:
    """List analysis jobs belonging strictly to the authenticated user."""
    return await container.job_store.list_jobs(user.user_id)


@router.get("/{job_id}", response_model=AnalysisState)
async def get_analysis(
    job_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> AnalysisState:
    """Return a single analysis job only if owned by the authenticated user."""
    state = await container.job_store.get_job(job_id, user.user_id)
    if state is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analiz işi bulunamadı.")
    return state


@router.post("/{job_id}/clarifications", response_model=AnalysisState)
async def submit_clarifications(
    job_id: UUID,
    payload: ClarificationsRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> AnalysisState:
    """Submit user answers to resume a paused ``needs_input`` job."""
    try:
        orchestrator = container.get_orchestrator()
        result = await orchestrator.resume_with_clarifications(
            job_id=job_id,
            user_id=user.user_id,
            answers=payload.answers,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analiz işi bulunamadı.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return result.state


@router.post("/{job_id}/cancel", response_model=AnalysisState)
async def cancel_analysis(
    job_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> AnalysisState:
    """Cancel a queued or needs_input job owned by the authenticated user."""
    try:
        orchestrator = container.get_orchestrator()
        return await orchestrator.cancel_job(job_id=job_id, user_id=user.user_id)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analiz işi bulunamadı.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch("/{job_id}/recommendations/{recommendation_id}", response_model=AnalysisState)
async def decide_recommendation(
    job_id: UUID,
    recommendation_id: str,
    payload: RecommendationDecisionRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    container: Annotated[ServiceContainer, Depends(get_service_container)],
) -> AnalysisState:
    """Persist accept/reject/defer decision for a specific recommendation."""
    try:
        orchestrator = container.get_orchestrator()
        return await orchestrator.update_recommendation_decision(
            job_id=job_id,
            user_id=user.user_id,
            recommendation_id=recommendation_id,
            decision=payload.decision,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
