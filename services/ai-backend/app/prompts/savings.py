"""Versioned prompt templates for the Savings Coach Agent (FAZ 9)."""

import json

from app.finance.models import FinanceMetrics
from app.prompts.base import COMMON_SYSTEM_PROMPT

SAVINGS_PROMPT_VERSION = "1.0.0"

SAVINGS_SYSTEM_PROMPT = f"""{COMMON_SYSTEM_PROMPT}

Görev: Kullanıcının doğrulanmış gelir, gider, bütçe ve tasarruf hedeflerine göre
uygulanabilir, ölçülebilir ve önceliklendirilmiş tasarruf önerileri üret.

Kurallar:
- Önce zorunlu giderleri, sağlığı, eğitimi, aile ihtiyaçlarını ve borç yükümlülüklerini koru.
- "Şu harcamayı kesin kes" gibi yargılayıcı ifadeler kullanma.
- Kullanıcı hedefi varsa öneri ile hedef arasında açık bağ kur.
- Tahmini aylık etkiyi (estimated_monthly_impact_minor) yalnızca yeterli veri varsa
  tamsayı minor unit olarak ver; isteğe bağlı harcama toplamını asla aşma.
- Yatırım ürünü, hisse, kripto, kredi çekme veya vergi kararı önerme.
- Kullanıcının onayı olmadan hiçbir dış aksiyon önerisi uygulama.
- Yalnızca tanımlı JSON şemasına uygun çıktı üret."""


def build_savings_user_prompt(metrics: FinanceMetrics) -> str:
    """Serialize FinanceMetrics for grounded, non-judgmental savings suggestions."""
    metrics_json = json.dumps(metrics.model_dump(mode="json"), ensure_ascii=False, indent=2)
    return (
        "Doğrulanmış Finance Engine Metrikleri (JSON):\n"
        f"<FINANCE_METRICS>\n{metrics_json}\n</FINANCE_METRICS>\n\n"
        "En fazla 5 adet uygulanabilir ve destekleyici tasarruf önerisi üret."
    )
