"""Factory and explicit transient-failure fallback wrapper for LLM providers."""

import logging
from typing import TypeVar

from pydantic import BaseModel

from app.core.config import Settings
from app.llm.base import LLMProvider
from app.llm.errors import LLMConfigurationError, LLMError
from app.llm.gemini_adapter import GeminiLLMProvider
from app.llm.local_adapter import LocalLLMProvider
from app.llm.openai_adapter import OpenAILLMProvider
from app.llm.types import LLMRequest, LLMResponse, ModelProfile

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class FallbackLLMProvider:
    """Delegates to primary, falling back ONLY on retryable provider outages.

    Never masks configuration errors (invalid model ID / missing API key) or
    schema validation failures with silent model substitution.
    """

    def __init__(self, primary: LLMProvider, fallback: LLMProvider) -> None:
        self._primary = primary
        self._fallback = fallback
        self.provider_name = primary.provider_name

    def resolve_model(self, profile: ModelProfile) -> str:
        return self._primary.resolve_model(profile)

    async def generate_structured(
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        try:
            return await self._primary.generate_structured(request, response_model)
        except LLMError as exc:
            if not exc.retryable:
                raise
            logger.warning(
                "llm_fallback primary=%s fallback=%s profile=%s code=%s",
                self._primary.provider_name,
                self._fallback.provider_name,
                request.profile,
                exc.code,
            )
            return await self._fallback.generate_structured(request, response_model)


def _build_single_provider(settings: Settings, name: str) -> LLMProvider:
    normalized = name.strip().lower()
    if normalized == "local":
        return LocalLLMProvider()
    if normalized == "gemini":
        return GeminiLLMProvider(settings)
    if normalized == "openai":
        return OpenAILLMProvider(settings)
    raise LLMConfigurationError(
        provider=normalized or "unknown",
        message=f"Desteklenmeyen veya henüz etkinleştirilmemiş LLM sağlayıcısı: '{normalized}'.",
    )


def create_llm_provider(
    settings: Settings,
    *,
    provider_name: str | None = None,
) -> LLMProvider:
    """Create the configured primary LLMProvider (with optional explicit fallback)."""
    primary_name = provider_name or settings.default_llm_provider
    primary = _build_single_provider(settings, primary_name)

    fallback_name = settings.fallback_llm_provider.strip().lower()
    if provider_name is None and fallback_name and fallback_name != primary_name.strip().lower():
        fallback = _build_single_provider(settings, fallback_name)
        return FallbackLLMProvider(primary, fallback)
    return primary
