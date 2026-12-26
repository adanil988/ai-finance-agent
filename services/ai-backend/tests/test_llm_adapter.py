"""Mock-based unit tests for the FAZ 5 LLM Provider Adapter layer."""

import logging
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from app.core.config import Settings
from app.llm import (
    FallbackLLMProvider,
    GeminiLLMProvider,
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMProviderUnavailableError,
    LLMRateLimitError,
    LLMRequest,
    LLMSchemaValidationError,
    LLMTimeoutError,
    ModelProfile,
    OpenAILLMProvider,
    TokenUsage,
    create_llm_provider,
    estimate_cost_usd,
)


class SampleOutput(BaseModel):
    summary: str
    item_count: int


class _FakeStatusError(Exception):
    def __init__(self, message: str, *, status_code: int, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.response = SimpleNamespace(status_code=status_code, headers=headers or {})


class _FakeGeminiClient:
    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []
        self.interactions = SimpleNamespace(create=self._create)

    def _create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class _FakeOpenAIClient:
    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []
        self.responses = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def _gemini_reply(text: str, *, inp: int = 1000, out: int = 200) -> Any:
    return SimpleNamespace(
        output_text=text,
        usage=SimpleNamespace(
            total_input_tokens=inp,
            total_output_tokens=out,
            total_cached_tokens=0,
            total_thought_tokens=0,
            total_tokens=inp + out,
        ),
    )


def _openai_reply(
    parsed: SampleOutput | None,
    text: str = "",
    *,
    inp: int = 1000,
    out: int = 200,
) -> Any:
    return SimpleNamespace(
        output_parsed=parsed,
        output_text=text,
        usage=SimpleNamespace(
            input_tokens=inp,
            output_tokens=out,
            total_tokens=inp + out,
            input_tokens_details=SimpleNamespace(cached_tokens=0),
        ),
    )


def _req(profile: ModelProfile = "extraction") -> LLMRequest:
    return LLMRequest(
        profile=profile,
        system_prompt="Yalnızca JSON döndür.",
        user_content="Sentetik test girdisi: 100 TL market.",
    )


async def test_missing_api_key_raises_config_error() -> None:
    settings = Settings(google_api_key="", openai_api_key="")
    gemini = GeminiLLMProvider(settings)
    with pytest.raises(LLMConfigurationError) as exc_info:
        await gemini.generate_structured(_req(), SampleOutput)
    assert exc_info.value.code == "PROVIDER_NOT_CONFIGURED"

    openai_p = OpenAILLMProvider(settings)
    with pytest.raises(LLMConfigurationError) as exc_oai:
        await openai_p.generate_structured(_req(), SampleOutput)
    assert exc_oai.value.code == "PROVIDER_NOT_CONFIGURED"


async def test_gemini_adapter_sends_store_false_and_estimates_decimal_cost() -> None:
    fake_client = _FakeGeminiClient([_gemini_reply('{"summary": "Tamam", "item_count": 2}')])
    settings = Settings(
        google_api_key="AIzaFakeTestKey1234567890",
        gemini_store_interactions=False,
        gemini_model_extraction="gemini-3.5-flash-lite",
    )
    provider = GeminiLLMProvider(settings, client=fake_client)

    res = await provider.generate_structured(_req("extraction"), SampleOutput)

    assert res.data == SampleOutput(summary="Tamam", item_count=2)
    assert res.provider == "gemini"
    assert res.model_id == "gemini-3.5-flash-lite"
    assert res.usage.total_tokens == 1200
    assert isinstance(res.estimated_cost_usd, Decimal)
    # 1000 * 0.30/1M + 200 * 2.50/1M = 0.000300 + 0.000500 = 0.000800
    assert res.estimated_cost_usd == Decimal("0.000800")

    sent = fake_client.calls[0]
    assert sent["store"] is False
    assert sent["response_format"]["mime_type"] == "application/json"
    assert sent["system_instruction"] == "Yalnızca JSON döndür."


async def test_openai_adapter_happy_path_and_model_override() -> None:
    parsed = SampleOutput(summary="Özet", item_count=1)
    fake_client = _FakeOpenAIClient([_openai_reply(parsed, inp=1_000_000, out=1_000_000)])
    settings = Settings(
        openai_api_key="sk-test-fake-key-1234567890",
        openai_model_analysis="gpt-6.2-sol",
    )
    provider = OpenAILLMProvider(settings, client=fake_client)

    res = await provider.generate_structured(_req("analysis"), SampleOutput)

    assert res.data == parsed
    assert res.provider == "openai"
    assert res.model_id == "gpt-6.2-sol"
    assert res.estimated_cost_usd == Decimal("12.000000")
    assert fake_client.calls[0]["store"] is False
    assert fake_client.calls[0]["text_format"] is SampleOutput


async def test_malformed_json_repairs_once_then_fails_if_still_invalid() -> None:
    # Case 1: repair succeeds on 2nd attempt
    client_ok = _FakeGeminiClient(
        [
            _gemini_reply("{broken json"),
            _gemini_reply('{"summary": "Onarıldı", "item_count": 1}'),
        ]
    )
    provider_ok = GeminiLLMProvider(Settings(google_api_key="AIzaFakeKey12345"), client=client_ok)
    res = await provider_ok.generate_structured(_req(), SampleOutput)
    assert res.repair_attempted is True
    assert res.attempts == 2
    assert res.data.summary == "Onarıldı"

    # Case 2: persistently broken JSON raises LLMSchemaValidationError
    client_bad = _FakeGeminiClient([_gemini_reply("{bad1"), _gemini_reply('{"wrong": 1}')])
    provider_bad = GeminiLLMProvider(Settings(google_api_key="AIzaFakeKey12345"), client=client_bad)
    with pytest.raises(LLMSchemaValidationError):
        await provider_bad.generate_structured(_req(), SampleOutput)
    assert len(client_bad.calls) == 2


async def test_auth_error_and_invalid_model_do_not_retry_and_redact_secret(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    secret = "AIzaSUPERSECRETKEY987654321"  # noqa: S105

    auth_client = _FakeGeminiClient([_FakeStatusError(f"Invalid key {secret}", status_code=401)])
    auth_provider = GeminiLLMProvider(
        Settings(google_api_key=secret, llm_max_retries=3),
        client=auth_client,
    )
    with pytest.raises(LLMAuthenticationError) as exc_auth:
        await auth_provider.generate_structured(_req(), SampleOutput)
    assert len(auth_client.calls) == 1
    assert secret not in str(exc_auth.value)
    assert secret not in caplog.text

    bad_model_client = _FakeGeminiClient([_FakeStatusError("Model not found", status_code=404)])
    bad_model_provider = GeminiLLMProvider(
        Settings(google_api_key=secret, llm_max_retries=3),
        client=bad_model_client,
    )
    with pytest.raises(LLMConfigurationError) as exc_model:
        await bad_model_provider.generate_structured(_req(), SampleOutput)
    assert exc_model.value.code == "INVALID_MODEL_ID"
    assert len(bad_model_client.calls) == 1


async def test_rate_limit_respects_retry_after_and_timeout_retries_bounded() -> None:
    delays: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        delays.append(seconds)

    rl_client = _FakeGeminiClient(
        [
            _FakeStatusError("Too many requests", status_code=429, headers={"Retry-After": "1.5"}),
            _FakeStatusError("Too many requests", status_code=429, headers={"Retry-After": "2.0"}),
        ]
    )
    rl_provider = GeminiLLMProvider(
        Settings(google_api_key="AIzaFakeKey12345", llm_max_retries=1),
        client=rl_client,
        sleep_fn=fake_sleep,
    )
    with pytest.raises(LLMRateLimitError):
        await rl_provider.generate_structured(_req(), SampleOutput)
    assert len(rl_client.calls) == 2
    assert delays == [1.5]

    delays.clear()
    timeout_client = _FakeGeminiClient([TimeoutError("slow"), TimeoutError("slow")])
    timeout_provider = GeminiLLMProvider(
        Settings(google_api_key="AIzaFakeKey12345", llm_max_retries=1),
        client=timeout_client,
        sleep_fn=fake_sleep,
    )
    with pytest.raises(LLMTimeoutError):
        await timeout_provider.generate_structured(_req(), SampleOutput)
    assert len(timeout_client.calls) == 2
    assert len(delays) == 1


async def test_fallback_provider_only_switches_on_retryable_errors() -> None:
    primary_outage = GeminiLLMProvider(
        Settings(google_api_key="AIzaFakeKey12345", llm_max_retries=0),
        client=_FakeGeminiClient([_FakeStatusError("503 down", status_code=503)]),
    )
    fallback_ok = OpenAILLMProvider(
        Settings(openai_api_key="sk-fake-key-12345", llm_max_retries=0),
        client=_FakeOpenAIClient([_openai_reply(SampleOutput(summary="Yedek", item_count=3))]),
    )
    combo = FallbackLLMProvider(primary_outage, fallback_ok)
    res = await combo.generate_structured(_req(), SampleOutput)
    assert res.provider == "openai"
    assert res.data.summary == "Yedek"

    primary_bad_model = GeminiLLMProvider(
        Settings(google_api_key="AIzaFakeKey12345", llm_max_retries=0),
        client=_FakeGeminiClient([_FakeStatusError("404 bad model", status_code=404)]),
    )
    combo_bad = FallbackLLMProvider(primary_bad_model, fallback_ok)
    with pytest.raises(LLMConfigurationError):
        await combo_bad.generate_structured(_req(), SampleOutput)

    # Factory rejects unknown provider name explicitly
    with pytest.raises(LLMConfigurationError):
        create_llm_provider(Settings(), provider_name="unknown-llm")

    # Unavailable error class exported cleanly
    assert LLMProviderUnavailableError(provider="gemini", message="down").retryable is True
    assert estimate_cost_usd("unknown-model", TokenUsage(input_tokens=50)) == Decimal("0.000000")
