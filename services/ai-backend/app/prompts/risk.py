"""Versioned prompt templates for the Risk & Anomaly Agent (FAZ 9)."""

import json

from app.finance.models import FinanceMetrics
from app.prompts.base import COMMON_SYSTEM_PROMPT

RISK_PROMPT_VERSION = "1.0.0"

RISK_SYSTEM_PROMPT = f"""{COMMON_SYSTEM_PROMPT}

Görev: Hesaplanmış metriklerde dikkat gerektiren örüntüleri ve riskleri belirle.

Kurallar:
- Her riskin nedenini ve kanıt metric_id değerini belirt.
- Kanıtı olmayan risk üretme.
- comparison.has_previous_period=false ise önceki döneme göre artış/azalış riski üretme.
- Risk seviyesini yalnızca info, low, medium, high olarak seç.
- Kullanıcıyı korkutma, suçlama veya kesin hüküm verme.
- Aynı bulguyu farklı başlıklarla tekrarlama.
- Yalnızca tanımlı JSON şemasına uygun çıktı üret."""


def build_risk_user_prompt(metrics: FinanceMetrics, *, duplicate_count: int = 0) -> str:
    """Serialize metrics and non-PII counts for risk evaluation."""
    metrics_json = json.dumps(metrics.model_dump(mode="json"), ensure_ascii=False, indent=2)
    return (
        f"Ek Bağlam: mükerrer_aday_sayısı={duplicate_count}, "
        f"yaklaşık_işlem_sayısı={metrics.approximate_count}\n\n"
        "Doğrulanmış Finance Engine Metrikleri (JSON):\n"
        f"<FINANCE_METRICS>\n{metrics_json}\n</FINANCE_METRICS>\n\n"
        "Kanıtlı risk veya dikkat noktalarını üret."
    )
