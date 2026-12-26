"""Supabase JWT verification dependency for FastAPI (JWKS-based ES256/RS256)."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from pydantic import BaseModel

from app.core.config import Settings, get_settings

_bearer_scheme = HTTPBearer(auto_error=False)
_UNAUTHORIZED_MESSAGE = "Kimlik doğrulaması gerekli veya oturum geçersiz."


class AuthenticatedUser(BaseModel):
    """Verified identity extracted strictly from a validated Supabase JWT."""

    user_id: UUID
    email: str | None = None
    role: str = "authenticated"


class SupabaseJWTVerifier:
    """Verifies Supabase asymmetric JWTs via the project JWKS endpoint.

    Never reads `user_metadata` for authorization decisions and never trusts
    client-supplied `user_id` parameters.
    """

    def __init__(
        self,
        *,
        jwks_url: str,
        audience: str = "authenticated",
        algorithms: tuple[str, ...] = ("ES256", "RS256"),
        key_resolver: Callable[[str], Any] | None = None,
    ) -> None:
        self._audience = audience
        self._algorithms = list(algorithms)
        self._jwks_client = None if key_resolver is not None else PyJWKClient(jwks_url)
        self._key_resolver = key_resolver

    def verify(self, token: str) -> AuthenticatedUser:
        try:
            if self._key_resolver is not None:
                signing_key: Any = self._key_resolver(token)
            elif self._jwks_client is not None:
                signing_key = self._jwks_client.get_signing_key_from_jwt(token).key
            else:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=_UNAUTHORIZED_MESSAGE,
                )

            payload: dict[str, Any] = jwt.decode(
                token,
                signing_key,
                algorithms=self._algorithms,
                audience=self._audience,
                options={"require": ["sub", "exp", "aud"]},
            )
            sub = payload.get("sub")
            if not isinstance(sub, str):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=_UNAUTHORIZED_MESSAGE,
                )

            role = payload.get("role")
            if role != "authenticated":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Bu kaynak için yetkiniz bulunmuyor.",
                )

            email_raw = payload.get("email")
            email = email_raw if isinstance(email_raw, str) else None
            return AuthenticatedUser(user_id=UUID(sub), email=email, role=role)
        except HTTPException:
            raise
        except (jwt.PyJWTError, ValueError, OSError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=_UNAUTHORIZED_MESSAGE,
            ) from exc


def get_jwt_verifier(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> SupabaseJWTVerifier:
    """Resolve the JWT verifier attached to app state or build one from settings."""
    cached = getattr(request.app.state, "jwt_verifier", None)
    if isinstance(cached, SupabaseJWTVerifier):
        return cached

    base_url = settings.supabase_url.rstrip("/")
    if not base_url:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=_UNAUTHORIZED_MESSAGE,
        )

    verifier = SupabaseJWTVerifier(jwks_url=f"{base_url}/auth/v1/.well-known/jwks.json")
    request.app.state.jwt_verifier = verifier
    return verifier


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),  # noqa: B008
    verifier: SupabaseJWTVerifier = Depends(get_jwt_verifier),  # noqa: B008
) -> AuthenticatedUser:
    """FastAPI dependency enforcing a valid Supabase Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=_UNAUTHORIZED_MESSAGE,
        )
    return verifier.verify(credentials.credentials)
