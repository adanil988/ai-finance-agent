"""Categorization Agent with persistent user overrides and guardrails (FAZ 7)."""

import logging
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.agents.base import AgentRunTelemetry, AgentSpec, hash_input_text
from app.agents.extraction import ExtractedItemKind
from app.finance.categories import (
    CategoryDictionaryEntry,
    build_active_category_map,
    is_category_kind_compatible,
)
from app.llm.base import LLMProvider
from app.llm.types import LLMRequest, TokenUsage
from app.prompts.base import redact_pii_for_llm
from app.prompts.categorization import (
    CATEGORIZATION_PROMPT_VERSION,
    CATEGORIZATION_SYSTEM_PROMPT,
    build_categorization_user_prompt,
)
from app.repositories.category_overrides import (
    CategoryOverrideRecord,
    CategoryOverrideStore,
    normalize_merchant_pattern,
)

logger = logging.getLogger(__name__)

DEFAULT_CATEGORIZATION_CONFIDENCE_THRESHOLD = Decimal("0.75")

AssignmentSource = Literal["user_override", "llm", "fallback_other"]

CATEGORIZATION_AGENT_SPEC = AgentSpec(
    name="categorization_agent",
    purpose=(
        "Çıkarılmış veya manuel işlemleri aktif kategori sözlüğüne göre sınıflandırır; "
        "kalıcı kullanıcı düzeltmelerini önceliklendirir ve düşük güven skorlarını "
        "incelemeye yönlendirir."
    ),
    prompt_version=CATEGORIZATION_PROMPT_VERSION,
    model_profile="categorization",
    allowed_tools=(),
    timeout_seconds=30,
    max_retries=2,
    max_output_tokens=2048,
    safety_rules=(
        "Yalnızca aktif kategori sözlüğündeki geçerli slug değerlerini kabul et.",
        "İşlem açıklamasını asla değiştirme; orijinal metni koru.",
        "Düşük güven skorlarında (< eşik) veya tür uyumsuzluğunda 'other' ve review işaretle.",
        "LLM'ye göndermeden önce işlem açıklamalarındaki PII desenlerini maskele.",
        "Ham işlem açıklamalarını loglara veya telemetriye yazma.",
        "Güven skorlarında yalnızca Decimal kullan (float yasak).",
    ),
)


class CategorizationItemInput(BaseModel):
    """Single item submitted to the Categorization Agent."""

    item_index: int = Field(ge=0)
    kind: ExtractedItemKind
    description: str = Field(min_length=1, max_length=500)
    amount_minor: int | None = Field(default=None, gt=0)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    suggested_category_slug: str | None = Field(default=None, max_length=64)


class CategorizationInput(BaseModel):
    """Batch input payload passed to the Categorization Agent."""

    user_id: UUID | None = None
    items: list[CategorizationItemInput] = Field(default_factory=list)
    available_categories: list[CategoryDictionaryEntry] = Field(default_factory=list)


class LLMCategorizationEntry(BaseModel):
    """Single category assignment emitted by the LLM (description intentionally omitted)."""

    model_config = ConfigDict(extra="forbid")

    item_index: int = Field(ge=0)
    category_slug: str = Field(min_length=1, max_length=64)
    subcategory: str | None = Field(default=None, max_length=80)
    reason_tr: str = Field(min_length=1, max_length=240)
    confidence: Decimal = Field(ge=Decimal("0"), le=Decimal("1"))
    needs_user_review: bool = False


class LLMCategorizationOutput(BaseModel):
    """Structured output contract returned by the LLMProvider."""

    model_config = ConfigDict(extra="forbid")

    assignments: list[LLMCategorizationEntry] = Field(default_factory=list)


class CategorizedItem(BaseModel):
    """Final guarded categorization result preserving the original description."""

    item_index: int = Field(ge=0)
    original_description: str
    kind: ExtractedItemKind
    category_slug: str
    category_id: UUID | None = None
    category_name_tr: str
    subcategory: str | None = None
    reason_tr: str
    confidence: Decimal = Field(ge=Decimal("0"), le=Decimal("1"))
    needs_user_review: bool
    assigned_by: AssignmentSource


class CategorizationOutput(BaseModel):
    """Batch output returned by the Categorization Agent."""

    items: list[CategorizedItem] = Field(default_factory=list)
    needs_user_review: bool = False
    review_item_indices: list[int] = Field(default_factory=list)


class CategorizationAgentResult(BaseModel):
    """Envelope combining validated categorization output and safe telemetry."""

    output: CategorizationOutput
    telemetry: AgentRunTelemetry
    redacted_pii_types: list[str] = Field(default_factory=list)
    short_circuited: bool = False


def _fallback_other_item(
    item: CategorizationItemInput,
    other_entry: CategoryDictionaryEntry,
    *,
    reason_tr: str,
    confidence: Decimal,
    subcategory: str | None = None,
) -> CategorizedItem:
    return CategorizedItem(
        item_index=item.item_index,
        original_description=item.description,
        kind=item.kind,
        category_slug=other_entry.slug,
        category_id=other_entry.category_id,
        category_name_tr=other_entry.name_tr,
        subcategory=subcategory,
        reason_tr=reason_tr,
        confidence=confidence,
        needs_user_review=True,
        assigned_by="fallback_other",
    )


def _compute_batch_input_hash(items: list[CategorizationItemInput]) -> str:
    canonical = "\n".join(
        f"{item.item_index}|{item.kind}|{item.description}"
        for item in sorted(items, key=lambda x: x.item_index)
    )
    return hash_input_text(canonical)


class CategorizationAgent:
    """Categorizes financial items using user overrides, LLMProvider, and guardrails."""

    spec: AgentSpec = CATEGORIZATION_AGENT_SPEC

    def __init__(
        self,
        provider: LLMProvider,
        *,
        override_store: CategoryOverrideStore | None = None,
        confidence_threshold: Decimal = DEFAULT_CATEGORIZATION_CONFIDENCE_THRESHOLD,
    ) -> None:
        if confidence_threshold <= Decimal("0") or confidence_threshold > Decimal("1"):
            raise ValueError("Güven eşiği 0 ile 1 arasında (0 hariç, 1 dahil) olmalıdır.")
        self._provider = provider
        self._override_store = override_store
        self._confidence_threshold = confidence_threshold

    async def record_user_correction(
        self,
        *,
        user_id: UUID,
        description: str,
        category_slug: str,
        available_categories: list[CategoryDictionaryEntry] | None = None,
    ) -> CategoryOverrideRecord:
        """Persist a user-confirmed category mapping for future short-circuit reuse."""
        if self._override_store is None:
            raise ValueError("Kategori düzeltmesi kaydetmek için override_store gereklidir.")

        active_map = build_active_category_map(available_categories)
        entry = active_map.get(category_slug)
        if entry is None:
            raise ValueError(f"Geçersiz kategori slug değeri: {category_slug}")

        pattern = normalize_merchant_pattern(description)
        if not pattern:
            raise ValueError("Kategori düzeltmesi için açıklama boş olamaz.")

        return await self._override_store.upsert_override(
            user_id=user_id,
            normalized_pattern=pattern,
            category_slug=entry.slug,
            category_id=entry.category_id,
        )

    def _build_guarded_llm_item(
        self,
        item: CategorizationItemInput,
        entry_from_llm: LLMCategorizationEntry | None,
        active_map: dict[str, CategoryDictionaryEntry],
        other_entry: CategoryDictionaryEntry,
    ) -> CategorizedItem:
        if entry_from_llm is None:
            return _fallback_other_item(
                item,
                other_entry,
                reason_tr="Model bu işlem için kategori döndürmedi; kullanıcı incelemesi gerekli.",
                confidence=Decimal("0.00"),
            )

        target_entry = active_map.get(entry_from_llm.category_slug)
        if target_entry is None:
            return _fallback_other_item(
                item,
                other_entry,
                reason_tr="Önerilen kategori aktif sözlükte bulunamadığı için Diğer seçildi.",
                confidence=entry_from_llm.confidence,
                subcategory=entry_from_llm.subcategory,
            )

        if not is_category_kind_compatible(item.kind, target_entry.kind):
            return _fallback_other_item(
                item,
                other_entry,
                reason_tr=(
                    f"'{target_entry.name_tr}' kategorisi işlem türüyle uyumlu olmadığı için "
                    "Diğer seçildi."
                ),
                confidence=entry_from_llm.confidence,
                subcategory=entry_from_llm.subcategory,
            )

        if entry_from_llm.confidence < self._confidence_threshold:
            return _fallback_other_item(
                item,
                other_entry,
                reason_tr=(
                    f"Kategori güven skoru ({entry_from_llm.confidence}) eşiğin altında olduğu "
                    "için Diğer seçildi."
                ),
                confidence=entry_from_llm.confidence,
                subcategory=entry_from_llm.subcategory,
            )

        needs_review = entry_from_llm.needs_user_review or target_entry.slug == "other"
        return CategorizedItem(
            item_index=item.item_index,
            original_description=item.description,
            kind=item.kind,
            category_slug=target_entry.slug,
            category_id=target_entry.category_id,
            category_name_tr=target_entry.name_tr,
            subcategory=entry_from_llm.subcategory,
            reason_tr=entry_from_llm.reason_tr,
            confidence=entry_from_llm.confidence,
            needs_user_review=needs_review,
            assigned_by="llm",
        )

    async def run(self, payload: CategorizationInput) -> CategorizationAgentResult:
        """Categorize a batch of items with user-override priority and guardrails."""
        input_hash = _compute_batch_input_hash(payload.items)

        if not payload.items:
            telemetry = AgentRunTelemetry(
                agent_name=self.spec.name,
                prompt_version=self.spec.prompt_version,
                provider="none",
                model_id="none",
                input_hash=input_hash,
                usage=TokenUsage(),
                latency_ms=0,
                estimated_cost_usd=Decimal("0"),
                attempts=0,
                repair_attempted=False,
                redacted_pii_types=[],
            )
            logger.info(
                "agent_short_circuit agent=%s prompt_version=%s input_hash=%s reason=empty",
                self.spec.name,
                self.spec.prompt_version,
                input_hash[:12],
            )
            return CategorizationAgentResult(
                output=CategorizationOutput(
                    items=[],
                    needs_user_review=False,
                    review_item_indices=[],
                ),
                telemetry=telemetry,
                redacted_pii_types=[],
                short_circuited=True,
            )

        active_map = build_active_category_map(payload.available_categories or None)
        other_entry = active_map["other"]
        resolved_by_index: dict[int, CategorizedItem] = {}
        unresolved: list[CategorizationItemInput] = []

        for item in payload.items:
            override: CategoryOverrideRecord | None = None
            if self._override_store is not None and payload.user_id is not None:
                pattern = normalize_merchant_pattern(item.description)
                if pattern:
                    override = await self._override_store.get_override(payload.user_id, pattern)

            if override is not None and override.category_slug in active_map:
                cat_entry = active_map[override.category_slug]
                resolved_by_index[item.item_index] = CategorizedItem(
                    item_index=item.item_index,
                    original_description=item.description,
                    kind=item.kind,
                    category_slug=cat_entry.slug,
                    category_id=override.category_id or cat_entry.category_id,
                    category_name_tr=cat_entry.name_tr,
                    subcategory=None,
                    reason_tr="Kullanıcının kayıtlı kategori tercihine göre atandı.",
                    confidence=Decimal("1.00"),
                    needs_user_review=False,
                    assigned_by="user_override",
                )
            else:
                unresolved.append(item)

        if not unresolved:
            ordered_items = [
                resolved_by_index[item.item_index]
                for item in sorted(payload.items, key=lambda x: x.item_index)
            ]
            telemetry = AgentRunTelemetry(
                agent_name=self.spec.name,
                prompt_version=self.spec.prompt_version,
                provider="none",
                model_id="none",
                input_hash=input_hash,
                usage=TokenUsage(),
                latency_ms=0,
                estimated_cost_usd=Decimal("0"),
                attempts=0,
                repair_attempted=False,
                redacted_pii_types=[],
            )
            logger.info(
                "agent_short_circuit agent=%s prompt_version=%s input_hash=%s "
                "reason=all_overrides items=%d",
                self.spec.name,
                self.spec.prompt_version,
                input_hash[:12],
                len(ordered_items),
            )
            return CategorizationAgentResult(
                output=CategorizationOutput(
                    items=ordered_items,
                    needs_user_review=False,
                    review_item_indices=[],
                ),
                telemetry=telemetry,
                redacted_pii_types=[],
                short_circuited=True,
            )

        redacted_types: list[str] = []
        prompt_items: list[tuple[int, str, str, int | None, str | None]] = []
        for item in unresolved:
            sanitized_desc, item_redacted = redact_pii_for_llm(item.description)
            for pii_type in item_redacted:
                if pii_type not in redacted_types:
                    redacted_types.append(pii_type)
            prompt_items.append(
                (item.item_index, item.kind, sanitized_desc, item.amount_minor, item.currency)
            )

        user_prompt = build_categorization_user_prompt(
            prompt_items,
            list(active_map.values()),
        )
        request = LLMRequest(
            profile=self.spec.model_profile,
            system_prompt=CATEGORIZATION_SYSTEM_PROMPT,
            user_content=user_prompt,
            max_output_tokens=self.spec.max_output_tokens,
            timeout_seconds=self.spec.timeout_seconds,
        )
        response = await self._provider.generate_structured(request, LLMCategorizationOutput)

        llm_by_index: dict[int, LLMCategorizationEntry] = {}
        for assignment in response.data.assignments:
            if assignment.item_index not in llm_by_index:
                llm_by_index[assignment.item_index] = assignment

        for item in unresolved:
            resolved_by_index[item.item_index] = self._build_guarded_llm_item(
                item,
                llm_by_index.get(item.item_index),
                active_map,
                other_entry,
            )

        ordered_items = [
            resolved_by_index[item.item_index]
            for item in sorted(payload.items, key=lambda x: x.item_index)
        ]
        review_indices = [item.item_index for item in ordered_items if item.needs_user_review]

        telemetry = AgentRunTelemetry(
            agent_name=self.spec.name,
            prompt_version=self.spec.prompt_version,
            provider=response.provider,
            model_id=response.model_id,
            input_hash=input_hash,
            usage=response.usage,
            latency_ms=response.latency_ms,
            estimated_cost_usd=response.estimated_cost_usd,
            attempts=response.attempts,
            repair_attempted=response.repair_attempted,
            redacted_pii_types=redacted_types,
        )

        logger.info(
            "agent_ok agent=%s prompt_version=%s provider=%s model=%s input_hash=%s "
            "items=%d overrides=%d review_count=%d pii_redacted=%d tokens=%d latency_ms=%d",
            self.spec.name,
            self.spec.prompt_version,
            response.provider,
            response.model_id,
            input_hash[:12],
            len(ordered_items),
            len(payload.items) - len(unresolved),
            len(review_indices),
            len(redacted_types),
            response.usage.total_tokens,
            response.latency_ms,
        )

        return CategorizationAgentResult(
            output=CategorizationOutput(
                items=ordered_items,
                needs_user_review=bool(review_indices),
                review_item_indices=review_indices,
            ),
            telemetry=telemetry,
            redacted_pii_types=redacted_types,
            short_circuited=False,
        )
