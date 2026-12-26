"""Versioned prompt templates for the Critic / QA Agent (FAZ 9)."""

import json
from typing import Any

from app.prompts.base import COMMON_SYSTEM_PROMPT

CRITIC_PROMPT_VERSION = "1.0.0"

CRITIC_SYSTEM_PROMPT = f"""{COMMON_SYSTEM_PROMPT}

Görev: Önceki agent çıktılarının doğruluğunu, tutarlılığını ve güvenlik sınırlarını denetle.

Kontrol listesi:
- Kaynağı olmayan rakam veya uydurma trend iddiası var mı?
- Finance Engine metrikleriyle çelişki var mı?
- Yanlış para birimi veya dönem bilgisi var mı?
- Eksik veya yaklaşık veri gizlenmiş mi?
- Öneriler gerçekçi, yargısız ve açıklanabilir mi?
- Yatırım, kredi, vergi veya hukuki tavsiye sınırı aşılmış mı?
- Tekrar eden öneri var mı?

Karar alanı (decision): approved, needs_revision, needs_user_clarification veya needs_review.
Sorunları issues listesinde kısa Türkçe maddeler halinde döndür.
Yalnızca tanımlı JSON şemasına uygun çıktı üret."""


def build_critic_user_prompt(payload: dict[str, Any]) -> str:
    """Serialize candidate agent outputs alongside verified metrics for QA review."""
    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        "Denetlenecek Analiz Paketi (JSON):\n"
        f"<AUDIT_PACKAGE>\n{serialized}\n</AUDIT_PACKAGE>\n\n"
        "Yukarıdaki kontrol listesine göre kalite denetimi sonucunu döndür."
    )
