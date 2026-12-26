"""Google Gemini adapter using the official `google-genai` Interactions API (v1)."""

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
    for attr in ("code", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None)
    return status if isinstance(status, int) else None


def _extract_usage(interaction: Any) -> TokenUsage:
    usage = getattr(interaction, "usage", None)
    if usage is None:
        return TokenUsage()
    input_t = int(getattr(usage, "total_input_tokens", 0) or 0)
    output_t = int(getattr(usage, "total_output_tokens", 0) or 0)
    cached_t = int(getattr(usage, "total_cached_tokens", 0) or 0)
    thought_t = int(getattr(usage, "total_thought_tokens", 0) or 0)
    total_t = int(getattr(usage, "total_tokens", 0) or (input_t + output_t + thought_t))
    return TokenUsage(
        input_tokens=input_t,
        output_tokens=output_t,
        cached_tokens=cached_t,
        thought_tokens=thought_t,
        total_tokens=total_t,
    )


class GeminiLLMProvider:
    """Adapter for Google Gemini via `client.interactions.create(..., store=False)`."""

    provider_name = "gemini"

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
            "extraction": self._settings.gemini_model_extraction,
            "categorization": self._settings.gemini_model_categorization,
            "analysis": self._settings.gemini_model_analysis,
            "risk": self._settings.gemini_model_risk,
            "savings": self._settings.gemini_model_savings,
            "critic": self._settings.gemini_model_critic,
            "report": self._settings.gemini_model_report,
        }
        model_id = mapping[profile].strip()
        if not model_id:
            raise LLMConfigurationError(
                provider=self.provider_name,
                code="INVALID_MODEL_ID",
                message=f"Gemini '{profile}' profili için model kimliği tanımlı değil.",
            )
        return model_id

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        api_key = self._settings.google_api_key.strip()
        if not api_key:
            raise LLMConfigurationError(
                provider=self.provider_name,
                message="GOOGLE_API_KEY tanımlı değil; Gemini sağlayıcısı kullanılamıyor.",
            )
        from google import genai

        self._client = genai.Client(api_key=api_key)
        return self._client

    def _normalize_error(self, exc: BaseException) -> LLMError:
        if isinstance(exc, LLMError):
            return exc
        safe_detail = sanitize_error_message(str(exc), secrets=(self._settings.google_api_key,))
        status = _extract_status_code(exc)

        if isinstance(exc, TimeoutError):
            return LLMTimeoutError(
                provider=self.provider_name,
                message="Gemini isteği zaman aşımına uğradı.",
            )
        if status in (401, 403):
            return LLMAuthenticationError(
                provider=self.provider_name,
                message=f"Gemini kimlik doğrulaması başarısız: {safe_detail}",
            )
        if status == 404:
            return LLMConfigurationError(
                provider=self.provider_name,
                code="INVALID_MODEL_ID",
                message=f"Geçersiz veya erişilemeyen Gemini modeli: {safe_detail}",
            )
        if status == 429:
            return LLMRateLimitError(
                provider=self.provider_name,
                message=f"Gemini istek limiti aşıldı: {safe_detail}",
                retry_after_seconds=_extract_retry_after(exc),
            )
        return LLMProviderUnavailableError(
            provider=self.provider_name,
            message=f"Gemini servisine şu anda ulaşılamıyor: {safe_detail}",
        )

    async def generate_structured(
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        model_id = self.resolve_model(request.profile)
        client = self._get_client()
        schema = response_model.model_json_schema()

        async def _invoke(req: LLMRequest) -> RawCallResult:
            def _sync_call() -> Any:
                return client.interactions.create(
                    model=model_id,
                    input=req.user_content,
                    system_instruction=req.system_prompt,
                    store=self._settings.gemini_store_interactions,
                    generation_config={"max_output_tokens": req.max_output_tokens},
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": schema,
                    },
                )

            try:
                interaction = await asyncio.to_thread(_sync_call)
            except Exception as exc:
                raise self._normalize_error(exc) from exc

            return RawCallResult(
                raw_text=getattr(interaction, "output_text", None),
                parsed=None,
                usage=_extract_usage(interaction),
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
