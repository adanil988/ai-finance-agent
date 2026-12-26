"""Shared FastAPI dependencies for container access and rate limiting (FAZ 10)."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.core.container import ServiceContainer
from app.security.auth import AuthenticatedUser, get_current_user


def get_service_container(request: Request) -> ServiceContainer:
    """Retrieve the active ServiceContainer from ``app.state``."""
    container = getattr(request.app.state, "container", None)
    if not isinstance(container, ServiceContainer):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Servis konteyneri başlatılamadı.",
        )
    return container


def enforce_rate_limit(
    *,
    scope: str,
    limit: int,
    window_seconds: int = 60,
) -> Callable[..., None]:
    """Return a FastAPI dependency enforcing per-user sliding-window rate limits."""

    def _dependency(
        user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        container: Annotated[ServiceContainer, Depends(get_service_container)],
    ) -> None:
        allowed, retry_after = container.rate_limiter.check(
            f"{scope}:{user.user_id}",
            limit=limit,
            window_seconds=window_seconds,
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Çok fazla istek gönderildi. Lütfen kısa süre sonra tekrar deneyin.",
                headers={"Retry-After": str(retry_after)},
            )

    return _dependency
