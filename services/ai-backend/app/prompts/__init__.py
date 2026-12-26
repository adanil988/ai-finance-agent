"""Versioned prompt templates package (FAZ 6-9)."""

from app.prompts.analysis import (
    ANALYSIS_PROMPT_VERSION,
    ANALYSIS_SYSTEM_PROMPT,
    build_analysis_user_prompt,
)
from app.prompts.base import (
    COMMON_SYSTEM_PROMPT,
    PROMPT_SYSTEM_VERSION,
    build_untrusted_user_block,
    detect_prompt_injection,
    escape_clarification_value,
    redact_pii_for_llm,
)
from app.prompts.categorization import (
    CATEGORIZATION_PROMPT_VERSION,
    CATEGORIZATION_SYSTEM_PROMPT,
    build_categorization_user_prompt,
    escape_transaction_items_tag,
)
from app.prompts.critic import (
    CRITIC_PROMPT_VERSION,
    CRITIC_SYSTEM_PROMPT,
    build_critic_user_prompt,
)
from app.prompts.extraction import (
    EXTRACTION_PROMPT_VERSION,
    EXTRACTION_SYSTEM_PROMPT,
    build_extraction_user_prompt,
)
from app.prompts.risk import (
    RISK_PROMPT_VERSION,
    RISK_SYSTEM_PROMPT,
    build_risk_user_prompt,
)
from app.prompts.savings import (
    SAVINGS_PROMPT_VERSION,
    SAVINGS_SYSTEM_PROMPT,
    build_savings_user_prompt,
)

__all__ = [
    "ANALYSIS_PROMPT_VERSION",
    "ANALYSIS_SYSTEM_PROMPT",
    "CATEGORIZATION_PROMPT_VERSION",
    "CATEGORIZATION_SYSTEM_PROMPT",
    "COMMON_SYSTEM_PROMPT",
    "CRITIC_PROMPT_VERSION",
    "CRITIC_SYSTEM_PROMPT",
    "EXTRACTION_PROMPT_VERSION",
    "EXTRACTION_SYSTEM_PROMPT",
    "PROMPT_SYSTEM_VERSION",
    "RISK_PROMPT_VERSION",
    "RISK_SYSTEM_PROMPT",
    "SAVINGS_PROMPT_VERSION",
    "SAVINGS_SYSTEM_PROMPT",
    "build_analysis_user_prompt",
    "build_categorization_user_prompt",
    "build_critic_user_prompt",
    "build_extraction_user_prompt",
    "build_risk_user_prompt",
    "build_savings_user_prompt",
    "build_untrusted_user_block",
    "detect_prompt_injection",
    "escape_clarification_value",
    "escape_transaction_items_tag",
    "redact_pii_for_llm",
]
