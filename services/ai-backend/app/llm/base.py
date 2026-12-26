"""Provider-agnostic LLMProvider protocol and resilient structured-call runner."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from app.llm.errors import (
    LLMError,
    LLMSchemaValidationError,
    LLMTimeoutError,
)
from app.llm.pricing import estimate_cost_usd
from app.llm.types import LLMRequest, LLMResponse, ModelProfile, TokenUsage

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)
SleepFn = Callable[[float], Awaitable[None]]

_REPAIR_INSTRUCTION = (
    "\n\n[SİSTEM DÜZELTME NOTU]: Önceki çıktı beklenen JSON şemasına uymadı. "
    "Yalnızca şemaya birebir uyan geçerli tek bir JSON nesnesi döndür; açıklama ekleme."
)


@dataclass(frozen=True)
class RawCallResult:
    """Raw provider response prior to Pydantic schema validation."""

    raw_text: str | None
    parsed: Any | None
    usage: TokenUsage


class LLMProvider(Protocol):
    """Protocol that every LLM provider adapter implements."""

    provider_name: str

    def resolve_model(self, profile: ModelProfile) -> str:
        """Return the configured model ID for the given agent profile."""
        ...

    async def generate_structured(
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        """Execute a structured generation call validated against response_model."""
        ...


def _sum_usage(a: TokenUsage, b: TokenUsage) -> TokenUsage:
    return TokenUsage(
        input_tokens=a.input_tokens + b.input_tokens,
        output_tokens=a.output_tokens + b.output_tokens,
        cached_tokens=a.cached_tokens + b.cached_tokens,
        thought_tokens=a.thought_tokens + b.thought_tokens,
        total_tokens=a.total_tokens + b.total_tokens,
    )


def _validate_output[T: BaseModel](
    result: RawCallResult,
    response_model: type[T],
    provider: str,
) -> T:
    if result.parsed is not None:
        if isinstance(result.parsed, response_model):
            return result.parsed
        return response_model.model_validate(result.parsed)

    if not result.raw_text or not result.raw_text.strip():
        raise LLMSchemaValidationError(
            provider=provider,
            message="Model boş yapılandırılmış çıktı döndürdü.",
        )

    return response_model.model_validate_json(result.raw_text)


async def run_resilient_structured_call[T: BaseModel](
    *,
    provider: str,
    model_id: str,
    request: LLMRequest,
    response_model: type[T],
    invoke: Callable[[LLMRequest], Awaitable[RawCallResult]],
    timeout_seconds: int,
    max_retries: int,
    sleep_fn: SleepFn = asyncio.sleep,
) -> LLMResponse[T]:
    """Execute a structured LLM call with timeout, bounded retry, and 1-shot JSON repair.

    Logs ONLY safe metadata (never API keys or user financial text).
    """
    started = time.perf_counter()
    effective_timeout = float(request.timeout_seconds or timeout_seconds)
    current_request = request
    total_usage = TokenUsage()
    attempts = 0
    repair_attempted = False
    transient_retries = 0

    while True:
        attempts += 1
        try:
            raw = await asyncio.wait_for(invoke(current_request), timeout=effective_timeout)
        except TimeoutError as exc:
            err = LLMTimeoutError(
                provider=provider,
                message=f"Model isteği zaman aşımına uğradı ({int(effective_timeout)}s).",
            )
            if transient_retries < max_retries:
                backoff = min(0.5 * (2**transient_retries), 10.0)
                transient_retries += 1
                logger.warning(
                    "llm_retry provider=%s model=%s profile=%s code=%s attempt=%d delay_s=%.2f",
                    provider,
                    model_id,
                    request.profile,
                    err.code,
                    attempts,
                    backoff,
                )
                await sleep_fn(backoff)
                continue
            logger.error(
                "llm_failed provider=%s model=%s profile=%s code=%s attempts=%d",
                provider,
                model_id,
                request.profile,
                err.code,
                attempts,
            )
            raise err from exc
        except LLMError as exc:
            if exc.retryable and transient_retries < max_retries:
                delay = (
                    min(max(exc.retry_after_seconds, 0.0), 30.0)
                    if exc.retry_after_seconds is not None
                    else min(0.5 * (2**transient_retries), 10.0)
                )
                transient_retries += 1
                logger.warning(
                    "llm_retry provider=%s model=%s profile=%s code=%s attempt=%d delay_s=%.2f",
                    provider,
                    model_id,
                    request.profile,
                    exc.code,
                    attempts,
                    delay,
                )
                await sleep_fn(delay)
                continue
            logger.error(
                "llm_failed provider=%s model=%s profile=%s code=%s attempts=%d",
                provider,
                model_id,
                request.profile,
                exc.code,
                attempts,
            )
            raise

        total_usage = _sum_usage(total_usage, raw.usage)

        try:
            validated = _validate_output(raw, response_model, provider)
        except (ValidationError, ValueError, LLMSchemaValidationError) as exc:
            if not repair_attempted:
                repair_attempted = True
                current_request = request.model_copy(
                    update={"user_content": f"{request.user_content}{_REPAIR_INSTRUCTION}"}
                )
                logger.warning(
                    "llm_schema_repair provider=%s model=%s profile=%s attempt=%d",
                    provider,
                    model_id,
                    request.profile,
                    attempts,
                )
                continue
            logger.error(
                "llm_schema_invalid provider=%s model=%s profile=%s attempts=%d",
                provider,
                model_id,
                request.profile,
                attempts,
            )
            raise LLMSchemaValidationError(
                provider=provider,
                message="Model çıktısı JSON şemasına uymuyor ve onarım denemesi başarısız oldu.",
            ) from exc

        latency_ms = max(0, int((time.perf_counter() - started) * 1000))
        cost = estimate_cost_usd(model_id, total_usage)
        logger.info(
            "llm_ok provider=%s model=%s profile=%s attempts=%d latency_ms=%d tokens=%d repair=%s",
            provider,
            model_id,
            request.profile,
            attempts,
            latency_ms,
            total_usage.total_tokens,
            repair_attempted,
        )
        return LLMResponse(
            data=validated,
            provider=provider,
            model_id=model_id,
            usage=total_usage,
            latency_ms=latency_ms,
            estimated_cost_usd=cost,
            repair_attempted=repair_attempted,
            attempts=attempts,
        )
