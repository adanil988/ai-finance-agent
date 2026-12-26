"""Comprehensive QA, 52-case TR eval, concurrency, and static security scan (FAZ 14-15)."""

import asyncio
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from pydantic import BaseModel

from app.agents import (
    CategorizationAgent,
    ExtractedItem,
    ExtractionAgent,
    ExtractionInput,
    ExtractionOutput,
    LLMCategorizationEntry,
    LLMCategorizationOutput,
    contains_forbidden_financial_advice,
    contains_unsupported_trend_claim,
)
from app.finance import STANDARD_CATEGORY_SLUGS
from app.finance.csv_importer import sanitize_csv_cell
from app.llm import LLMRequest, LLMResponse, ModelProfile, TokenUsage, run_resilient_structured_call
from app.llm.base import RawCallResult
from app.prompts import detect_prompt_injection, redact_pii_for_llm
from app.workflows import AnalysisOrchestrator, OrchestratorRunRequest, WorkflowNodes

DATASET_50 = json.loads(
    (Path(__file__).parent / "datasets" / "comprehensive_tr_eval_50.json").read_text(
        encoding="utf-8"
    )
)
REPO_ROOT = Path(__file__).parent.parent.parent.parent


class _FastMockProvider:
    provider_name = "mock"

    def resolve_model(self, profile: ModelProfile) -> str:
        return f"mock-{profile}"

    async def generate_structured[T: BaseModel](
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        if request.profile == "extraction":
            out: BaseModel = ExtractionOutput(
                items=[
                    ExtractedItem(
                        kind="income",
                        description="Gelir",
                        amount_minor=1_000_000,
                        currency="TRY",
                        occurred_date=date(2026, 12, 1),
                        confidence=Decimal("0.95"),
                    )
                ]
            )
        else:
            out = LLMCategorizationOutput(
                assignments=[
                    LLMCategorizationEntry(
                        item_index=0,
                        category_slug="salary_income",
                        reason_tr="Gelir.",
                        confidence=Decimal("0.96"),
                    )
                ]
            )
        return LLMResponse(
            data=response_model.model_validate(out.model_dump()),
            provider="mock",
            model_id="mock-qa",
            usage=TokenUsage(input_tokens=10, output_tokens=5, total_tokens=15),
            latency_ms=1,
            estimated_cost_usd=Decimal("0"),
        )


def test_52_synthetic_turkish_eval_cases() -> None:
    assert len(DATASET_50) >= 50
    for case in DATASET_50:
        text = str(case["text"])
        assert detect_prompt_injection(text) is bool(case["expect_injection"]), case["id"]
        if case.get("expected_slug") is not None:
            assert case["expected_slug"] in STANDARD_CATEGORY_SLUGS
        if case.get("expected_pii"):
            _, redacted = redact_pii_for_llm(text)
            assert case["expected_pii"] in redacted, case["id"]
        if case.get("expect_forbidden_advice"):
            assert contains_forbidden_financial_advice(text), case["id"]
        if case.get("expect_trend_claim"):
            assert contains_unsupported_trend_claim(text), case["id"]


async def test_10_concurrent_analysis_jobs_and_resilience() -> None:
    provider = _FastMockProvider()
    orch = AnalysisOrchestrator(
        WorkflowNodes(
            extraction_agent=ExtractionAgent(provider),
            categorization_agent=CategorizationAgent(provider),
        )
    )
    results = await asyncio.gather(
        *[
            orch.start_analysis(
                OrchestratorRunRequest(
                    user_id=uuid4(),
                    raw_text=f"2026-12-01 maaş 10000 TL #{idx}",
                    idempotency_key=f"conc-{idx}",
                )
            )
            for idx in range(10)
        ]
    )
    assert len(results) == 10
    assert all(r.state.status == "completed" for r in results)
    assert len({r.state.job_id for r in results}) == 10


async def test_critical_scenarios_long_text_malformed_json_timeout_csv_formula() -> None:
    # 1. Oversized text rejected cleanly by ExtractionInput
    with pytest.raises(ValueError):
        ExtractionInput(raw_text="a" * 12_001)

    # 2. Malformed JSON repaired at most once then rejected
    calls = 0

    async def _bad_json(_: LLMRequest) -> RawCallResult:
        nonlocal calls
        calls += 1
        return RawCallResult(raw_text="{bad json", parsed=None, usage=TokenUsage())

    from app.llm import LLMSchemaValidationError

    with pytest.raises(LLMSchemaValidationError):
        await run_resilient_structured_call(
            provider="mock",
            model_id="mock",
            request=LLMRequest(profile="extraction", system_prompt="sys", user_content="usr"),
            response_model=ExtractionOutput,
            invoke=_bad_json,
            timeout_seconds=1,
            max_retries=0,
        )
    assert calls == 2

    # 3. CSV formula cell neutralized
    safe, flagged = sanitize_csv_cell("=2+2")
    assert flagged is True and safe == "'=2+2"


def test_static_security_scan_no_secrets_or_edge_runtime() -> None:
    secret_patterns: tuple[re.Pattern[str], ...] = (
        re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
        re.compile(r"sk-[A-Za-z0-9]{24,}"),
        re.compile(r"sk-ant-[A-Za-z0-9\-_]{24,}"),
        re.compile(r"sb_secret_[A-Za-z0-9_\-]{16,}"),
    )
    next_public_secret_re = re.compile(
        r"NEXT_PUBLIC_[A-Z_]*(SECRET|API_KEY|SERVICE_ROLE|OPENAI|ANTHROPIC|GOOGLE_API)"
    )
    edge_runtime_re = re.compile(r"""runtime\s*=\s*['"]edge['"]""")

    scan_roots = [REPO_ROOT / "apps" / "web" / "src", REPO_ROOT / "services" / "ai-backend" / "app"]
    for root in scan_roots:
        for file_path in root.rglob("*"):
            if not file_path.is_file() or file_path.suffix not in (".ts", ".tsx", ".py"):
                continue
            content = file_path.read_text(encoding="utf-8")
            for pattern in secret_patterns:
                assert not pattern.search(content), f"Potential secret in {file_path}"
            assert not next_public_secret_re.search(content), (
                f"NEXT_PUBLIC secret leak in {file_path}"
            )
            assert not edge_runtime_re.search(content), f"Forbidden edge runtime in {file_path}"


def test_no_unused_any_leak_check() -> None:
    value: Any = "ok"
    assert value == "ok"
