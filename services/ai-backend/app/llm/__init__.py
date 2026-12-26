"""Provider-agnostic LLM adapter layer (FAZ 5)."""

from app.llm.base import LLMProvider, RawCallResult, run_resilient_structured_call
from app.llm.errors import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMError,
    LLMProviderUnavailableError,
    LLMRateLimitError,
    LLMSchemaValidationError,
    LLMTimeoutError,
    sanitize_error_message,
)
from app.llm.factory import FallbackLLMProvider, create_llm_provider
from app.llm.gemini_adapter import GeminiLLMProvider
from app.llm.local_adapter import LocalLLMProvider
from app.llm.openai_adapter import OpenAILLMProvider
from app.llm.pricing import MODEL_PRICING_PER_MILLION_USD, ModelPricing, estimate_cost_usd
from app.llm.types import LLMRequest, LLMResponse, ModelProfile, TokenUsage

__all__ = [
    "MODEL_PRICING_PER_MILLION_USD",
    "FallbackLLMProvider",
    "GeminiLLMProvider",
    "LLMAuthenticationError",
    "LLMConfigurationError",
    "LLMError",
    "LLMProvider",
    "LLMProviderUnavailableError",
    "LLMRateLimitError",
    "LLMRequest",
    "LLMResponse",
    "LLMSchemaValidationError",
    "LLMTimeoutError",
    "LocalLLMProvider",
    "ModelPricing",
    "ModelProfile",
    "OpenAILLMProvider",
    "RawCallResult",
    "TokenUsage",
    "create_llm_provider",
    "estimate_cost_usd",
    "run_resilient_structured_call",
    "sanitize_error_message",
]
