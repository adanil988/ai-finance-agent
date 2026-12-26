"""OpenAI adapter using the official `openai` Responses API (`responses.parse`)."""

import asyncio
from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.config import Settings
from app.llm.base import RawCallResult, SleepFn, run_resilient_structured_call
from app.llm.errors import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMProviderUnavailableError,
    LLMRateLimitError,
    LLMTimeoutError,
    sanitize_error_message,
)
from app.llm.types import LLMRequest, LLMResponse, ModelProfile, TokenUsage

T = TypeVar("T", bound=BaseModel)


def _extract_retry_after(exc: BaseException) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _extract_status_code(exc: BaseException) -> int | None:
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        return status
    response = getattr(exc, "response", None)
    resp_status = getattr(response, "status_code", None)
    return resp_status if isinstance(resp_status, int) else None


def _extract_usage(response: Any) -> TokenUsage:
    usage = getattr(response, "usage", None)
    if usage is None:
        return TokenUsage()
    input_t = int(getattr(usage, "input_tokens", 0) or 0)
    output_t = int(getattr(usage, "output_tokens", 0) or 0)
    total_t = int(getattr(usage, "total_tokens", 0) or (input_t + output_t))
    input_details = getattr(usage, "input_tokens_details", None)
    cached_t = int(getattr(input_details, "cached_tokens", 0) or 0) if input_details else 0
    return TokenUsage(
        input_tokens=input_t,
        output_tokens=output_t,
        cached_tokens=cached_t,
        thought_tokens=0,
        total_tokens=total_t,
    )


class OpenAILLMProvider:
    """Adapter for OpenAI via `client.responses.parse(..., store=False)`."""

    provider_name = "openai"

    def __init__(
        self,
        settings: Settings,
        *,
        client: Any | None = None,
        sleep_fn: SleepFn = asyncio.sleep,
    ) -> None:
        self._settings = settings
        self._client = client
        self._sleep_fn = sleep_fn

    def resolve_model(self, profile: ModelProfile) -> str:
        mapping: dict[ModelProfile, str] = {
            "extraction": self._settings.openai_model_extraction,
            "categorization": self._settings.openai_model_categorization,
            "analysis": self._settings.openai_model_analysis,
            "risk": self._settings.openai_model_risk,
            "savings": self._settings.openai_model_savings,
            "critic": self._settings.openai_model_critic,
            "report": self._settings.openai_model_report,
        }
        model_id = mapping[profile].strip()
        if not model_id:
            raise LLMConfigurationError(
                provider=self.provider_name,
                code="INVALID_MODEL_ID",
                message=f"OpenAI '{profile}' profili için model kimliği tanımlı değil.",
            )
        return model_id

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        api_key = self._settings.openai_api_key.strip()
        if not api_key:
            raise LLMConfigurationError(
                provider=self.provider_name,
                message="OPENAI_API_KEY tanımlı değil; OpenAI sağlayıcısı kullanılamıyor.",
            )
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key)
        return self._client

    def _normalize_error(self, exc: BaseException) -> LLMError:
        if isinstance(exc, LLMError):
            return exc
        safe_detail = sanitize_error_message(str(exc), secrets=(self._settings.openai_api_key,))
        status = _extract_status_code(exc)

        if isinstance(exc, TimeoutError) or type(exc).__name__ == "APITimeoutError":
            return LLMTimeoutError(
                provider=self.provider_name,
                message="OpenAI isteği zaman aşımına uğradı.",
            )
        if status in (401, 403):
            return LLMAuthenticationError(
                provider=self.provider_name,
                message=f"OpenAI kimlik doğrulaması başarısız: {safe_detail}",
            )
        if status == 404:
            return LLMConfigurationError(
                provider=self.provider_name,
                code="INVALID_MODEL_ID",
                message=f"Geçersiz veya erişilemeyen OpenAI modeli: {safe_detail}",
            )
        if status == 429:
            return LLMRateLimitError(
                provider=self.provider_name,
                message=f"OpenAI istek limiti aşıldı: {safe_detail}",
                retry_after_seconds=_extract_retry_after(exc),
            )
        return LLMProviderUnavailableError(
            provider=self.provider_name,
            message=f"OpenAI servisine şu anda ulaşılamıyor: {safe_detail}",
        )

    async def generate_structured(
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        model_id = self.resolve_model(request.profile)
        client = self._get_client()

        async def _invoke(req: LLMRequest) -> RawCallResult:
            def _sync_call() -> Any:
                return client.responses.parse(
                    model=model_id,
                    instructions=req.system_prompt,
                    input=req.user_content,
                    text_format=response_model,
                    max_output_tokens=req.max_output_tokens,
                    store=False,
                )

            try:
                response = await asyncio.to_thread(_sync_call)
            except Exception as exc:
                raise self._normalize_error(exc) from exc

            return RawCallResult(
                raw_text=getattr(response, "output_text", None),
                parsed=getattr(response, "output_parsed", None),
                usage=_extract_usage(response),
            )

        return await run_resilient_structured_call(
            provider=self.provider_name,
            model_id=model_id,
            request=request,
            response_model=response_model,
            invoke=_invoke,
            timeout_seconds=self._settings.llm_request_timeout_seconds,
            max_retries=self._settings.llm_max_retries,
            sleep_fn=self._sleep_fn,
        )
