"""Application configuration loaded strictly from environment variables."""

from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings.

    Empty LLM API keys never prevent the service from starting; they are only
    validated when a specific provider is invoked (FAZ 5+).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ai-backend"
    app_version: str = "0.1.0"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"

    allowed_origins: str = "http://localhost:3000"
    api_internal_secret: str = ""

    # Supabase (configured in FAZ 2+)
    supabase_url: str = ""
    supabase_secret_key: str = ""

    # LLM Provider Defaults (zero-key local engine by default; optional gemini/openai)
    default_llm_provider: Literal["local", "gemini", "openai", "anthropic"] = "local"
    fallback_llm_provider: str = ""

    google_api_key: str = ""
    gemini_store_interactions: bool = False
    gemini_model_extraction: str = "gemini-3.5-flash-lite"
    gemini_model_categorization: str = "gemini-3.5-flash-lite"
    gemini_model_analysis: str = "gemini-4-hydrogen"
    gemini_model_risk: str = "gemini-4-hydrogen"
    gemini_model_savings: str = "gemini-4-hydrogen"
    gemini_model_critic: str = "gemini-3.5-flash-lite"
    gemini_model_report: str = "gemini-3.5-flash-lite"

    openai_api_key: str = ""
    openai_model_extraction: str = "gpt-6-luna"
    openai_model_categorization: str = "gpt-6-luna"
    openai_model_analysis: str = "gpt-6.2-sol"
    openai_model_risk: str = "gpt-6.2-sol"
    openai_model_savings: str = "gpt-6.2-sol"
    openai_model_critic: str = "gpt-6.1-terra"
    openai_model_report: str = "gpt-6.1-terra"

    anthropic_api_key: str = ""
    claude_model_extraction: str = "claude-haiku-5-5"
    claude_model_categorization: str = "claude-haiku-5-5"
    claude_model_analysis: str = "claude-sonnet-5-6"
    claude_model_risk: str = "claude-sonnet-5-6"
    claude_model_savings: str = "claude-sonnet-5-6"
    claude_model_critic: str = "claude-sonnet-5-6"
    claude_model_report: str = "claude-haiku-5-5"

    llm_request_timeout_seconds: int = 30
    llm_max_retries: int = 2
    categorization_confidence_threshold: Decimal = Field(
        default=Decimal("0.75"),
        gt=Decimal("0"),
        le=Decimal("1"),
    )
    max_analysis_input_chars: int = 12_000
    max_csv_upload_mb: int = 4

    def parse_allowed_origins(self) -> list[str]:
        """Return trimmed CORS origin list."""
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cached settings accessor."""
    return Settings()
