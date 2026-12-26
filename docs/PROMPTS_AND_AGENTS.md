# PROMPTS_AND_AGENTS.md — Ajan Görevleri ve Prompt Versiyonları

| Ajan | Dosya | Prompt Versiyonu | Model Profili | Varsayılan Free Tier (Geliştirme) | Temel Güvenlik Kuralı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Extraction Agent** | `app/agents/extraction.py` | `1.0.0` | `extraction` | `gemini-3.5-flash-lite` | Eksik tutar/para/tarih tahmin edilmez; PII maskeleme & `<UNTRUSTED_USER_DATA>` izolasyonu |
| **Categorization Agent** | `app/agents/categorization.py` | `1.0.0` | `categorization` | `gemini-3.5-flash-lite` | 17 standart kategori; kullanıcı düzeltmesi kısa devresi; düşük güven (`< 0.75`) → `other`/review |
| **Finance Engine** | `app/finance/engine.py` | *Deterministik* | *LLM Yok* | — | %100 `int` minor unit & `Decimal` `ROUND_HALF_UP`; sıfır `float` |
| **Financial Analysis Agent** | `app/agents/analysis.py` | `1.0.0` | `analysis` | `gemini-4-hydrogen` | Önceki dönem yoksa trend iddiası reddedilir; `metric_id` zorunlu |
| **Risk & Anomaly Agent** | `app/agents/risk.py` | `1.0.0` | `risk` | `gemini-4-hydrogen` | Deterministik risk kurallarıyla birleştirilir; kanıtsız risk yok |
| **Savings Coach Agent** | `app/agents/savings.py` | `1.0.0` | `savings` | `gemini-4-hydrogen` | Yatırım/kredi/vergi tavsiye engeli; etki tahmini isteğe bağlı harcamayı aşamaz |
| **Critic / QA Agent** | `app/agents/critic.py` | `1.0.0` | `critic` | `gemini-3.5-flash-lite` | Kural ihlali varsa LLM onaylasa dahi `needs_revision` / `needs_review`; max 1 revizyon |
| **Report Renderer** | `app/reports/renderer.py` | *Deterministik* | *LLM Yok* | — | XSS-safe HTML & Türkçe TTF destekli PDF; HMAC imzalı kısa süreli indirme |
