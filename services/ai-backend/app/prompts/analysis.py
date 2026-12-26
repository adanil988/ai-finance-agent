"""Versioned prompt templates for the Financial Analysis Agent (FAZ 9)."""

import json

from app.finance.models import FinanceMetrics
from app.prompts.base import COMMON_SYSTEM_PROMPT

ANALYSIS_PROMPT_VERSION = "1.0.0"

ANALYSIS_SYSTEM_PROMPT = f"""{COMMON_SYSTEM_PROMPT}

Görev: Finance Engine tarafından deterministik olarak hesaplanmış metrikleri yorumla.

Kurallar:
- Toplam, oran veya yüzdeyi asla yeniden hesaplama; yalnızca sağlanan değerleri kullan.
- Önceki dönem verisi yoksa (comparison.has_previous_period=false) kesinlikle
  trend, artış veya azalış iddiasında bulunma.
- Her içgörünün dayandığı metric_id alanını açıkça doldur.
- Gözlem (observation_tr) ile yorumu (interpretation_tr) ayrı alanlarda döndür.
- Eksik veri veya yaklaşık tutar varsa açıkça belirt.
- Yalnızca tanımlı JSON şemasına uygun çıktı üret."""


def build_analysis_user_prompt(metrics: FinanceMetrics) -> str:
    """Serialize FinanceMetrics safely for interpretation."""
    metrics_json = json.dumps(metrics.model_dump(mode="json"), ensure_ascii=False, indent=2)
    return (
        "Doğrulanmış Finance Engine Metrikleri (JSON):\n"
        f"<FINANCE_METRICS>\n{metrics_json}\n</FINANCE_METRICS>\n\n"
        "Yukarıdaki metriklerden en fazla 6 adet kısa, kanıtlı ve nesnel Türkçe içgörü üret."
    )
