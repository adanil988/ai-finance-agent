"""Analysis job persistence protocol and user-isolated in-memory store (FAZ 8)."""

from typing import Protocol
from uuid import UUID

from app.workflows.state import AnalysisState


class AnalysisJobStore(Protocol):
    """Storage protocol for user-scoped workflow state and idempotency lookup."""

    async def get_job(self, job_id: UUID, user_id: UUID) -> AnalysisState | None:
        """Return job state only if it belongs to user_id (IDOR-safe)."""
        ...

    async def get_by_idempotency_key(
        self,
        user_id: UUID,
        idempotency_key: str,
    ) -> AnalysisState | None:
        """Return existing job state matching (user_id, idempotency_key), if any."""
        ...

    async def save_job(self, state: AnalysisState) -> AnalysisState:
        """Persist or overwrite job state and return a detached copy."""
        ...

    async def list_jobs(self, user_id: UUID) -> list[AnalysisState]:
        """List all jobs belonging strictly to user_id."""
        ...

    async def delete_user_jobs(self, user_id: UUID) -> int:
        """Delete all analysis jobs belonging strictly to user_id."""
        ...


class InMemoryAnalysisJobStore:
    """User-isolated, deep-copying in-memory store for tests and local orchestration."""

    def __init__(self) -> None:
        self._jobs: dict[UUID, AnalysisState] = {}
        self._idempotency_index: dict[tuple[UUID, str], UUID] = {}

    async def get_job(self, job_id: UUID, user_id: UUID) -> AnalysisState | None:
        state = self._jobs.get(job_id)
        if state is None or state.user_id != user_id:
            return None
        return state.model_copy(deep=True)

    async def get_by_idempotency_key(
        self,
        user_id: UUID,
        idempotency_key: str,
    ) -> AnalysisState | None:
        job_id = self._idempotency_index.get((user_id, idempotency_key))
        if job_id is None:
            return None
        return await self.get_job(job_id, user_id)

    async def save_job(self, state: AnalysisState) -> AnalysisState:
        snapshot = state.model_copy(deep=True)
        self._jobs[snapshot.job_id] = snapshot
        if snapshot.idempotency_key is not None:
            self._idempotency_index[(snapshot.user_id, snapshot.idempotency_key)] = snapshot.job_id
        return snapshot.model_copy(deep=True)

    async def list_jobs(self, user_id: UUID) -> list[AnalysisState]:
        jobs = [
            state.model_copy(deep=True) for state in self._jobs.values() if state.user_id == user_id
        ]
        return sorted(
            jobs, key=lambda s: s.started_at or s.completed_at or s.job_id.int, reverse=True
        )

    async def delete_user_jobs(self, user_id: UUID) -> int:
        target_ids = [job_id for job_id, state in self._jobs.items() if state.user_id == user_id]
        for job_id in target_ids:
            state = self._jobs.pop(job_id)
            if state.idempotency_key is not None:
                self._idempotency_index.pop((user_id, state.idempotency_key), None)
        return len(target_ids)
