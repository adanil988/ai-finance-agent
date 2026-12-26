"""Authenticated user identity endpoint."""

from fastapi import APIRouter, Depends

from app.security.auth import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=AuthenticatedUser)
async def get_me(
    current_user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
) -> AuthenticatedUser:
    """Return the verified user identity extracted from the Supabase JWT."""
    return current_user
