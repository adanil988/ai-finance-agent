"""Normalized LLM provider errors with secret redaction."""

import re
from collections.abc import Iterable

_KEY_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_\-]{10,}"),
    re.compile(r"sk-[0-9A-Za-z_\-]{10,}"),
    re.compile(r"Bearer\s+\S+", re.IGNORECASE),
)


def sanitize_error_message(raw: str, secrets: Iterable[str] = ()) -> str:
    """Redact API keys, bearer tokens, and explicit secret substrings."""
    cleaned = raw
    for secret in secrets:
        if secret and len(secret) >= 4:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    for pattern in _KEY_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned[:400]


class LLMError(Exception):
    """Base exception for all normalized LLM provider failures."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        provider: str,
        retryable: bool = False,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message
        self.provider = provider
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


class LLMConfigurationError(LLMError):
    """Missing API key, unsupported provider, or invalid model ID (never retried)."""

    def __init__(
        self,
        *,
        provider: str,
        message: str,
        code: str = "PROVIDER_NOT_CONFIGURED",
    ) -> None:
        super().__init__(code=code, message=message, provider=provider, retryable=False)


class LLMAuthenticationError(LLMError):
    """Invalid or unauthorized API credentials (never retried)."""

    def __init__(self, *, provider: str, message: str) -> None:
        super().__init__(
            code="PROVIDER_AUTH_ERROR",
            message=message,
            provider=provider,
            retryable=False,
        )


class LLMRateLimitError(LLMError):
    """Rate limit exceeded (retryable honoring Retry-After)."""

    def __init__(
        self,
        *,
        provider: str,
        message: str,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(
            code="PROVIDER_RATE_LIMITED",
            message=message,
            provider=provider,
            retryable=True,
            retry_after_seconds=retry_after_seconds,
        )


class LLMTimeoutError(LLMError):
    """Provider request exceeded configured timeout (retryable)."""

    def __init__(self, *, provider: str, message: str) -> None:
        super().__init__(
            code="PROVIDER_TIMEOUT",
            message=message,
            provider=provider,
            retryable=True,
        )


class LLMProviderUnavailableError(LLMError):
    """Temporary network or 5xx provider failure (retryable)."""

    def __init__(self, *, provider: str, message: str) -> None:
        super().__init__(
            code="PROVIDER_UNAVAILABLE",
            message=message,
            provider=provider,
            retryable=True,
        )


class LLMSchemaValidationError(LLMError):
    """Model output failed JSON or Pydantic schema validation even after repair."""

    def __init__(self, *, provider: str, message: str) -> None:
        super().__init__(
            code="LLM_INVALID_STRUCTURED_OUTPUT",
            message=message,
            provider=provider,
            retryable=False,
        )
