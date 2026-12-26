# API_STRATEGY.md — LLM Sağlayıcıları ve API Stratejisi

> **Son Doğrulama:** 26 Aralık 2026  
> **Kapsam:** OpenAI, Google Gemini ve Anthropic Claude resmî API/SDK/fiyat doğrulaması

Bu dokümanda yer alan tüm model kimlikleri, limitler ve birim fiyatlar 26 Aralık 2026 itibarıyla resmî dokümantasyonlardan ve Gemini Docs MCP sunucusundan doğrulanmıştır.

---

## 1. Sağlayıcı Bazlı Doğrulanmış Modeller ve Fiyatlar (USD / 1M Token)

### 1.1 OpenAI API — `openai >= 3.74.0`
- **Önerilen API Yüzeyi:** Responses API (`client.responses.parse(..., text_format=PydanticModel)`)
- **Structured Output:** `strict=True` / doğrudan Pydantic v2 modeli desteği.

| Model ID | Kullanım Profili | Giriş | Cached Giriş | Çıkış | Bağlam / Max Çıkış |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `gpt-6-luna` | Yüksek hacim, çıkarım & sınıflandırma | \$0.10 | — | \$0.50 | ~922K / 128K |
| `gpt-6.1-terra` | Hızlı muhakeme, Critic & özet | \$1.00 | — | \$5.00 | 1.05M / 128K |
| `gpt-6.2-sol` | Dengeli ajan görevleri & analiz | \$2.00 | \$0.10 | \$10.00 | 1.05M / 128K |
| `gpt-6.3-astra` | Üst düzey karmaşık muhakeme (eskalasyon) | \$8.00 | \$0.40 | \$40.00 | 1.05M / 128K |

*Not: Muhakeme (reasoning) tokenları çıkış token tarifesinden ücretlendirilir. Bölgesel veri yerleşimi uçları ek ~%10 maliyet getirebilir.*

### 1.2 Google Gemini API — `google-genai >= 3.11.1`
- **Önerilen API Yüzeyi:** Stable `v1` Interactions API (`client.interactions.create(...)`)
- **Legacy SDK Uyarısı:** `google-generativeai` (Python) ve `@google/generative-ai` (JS) **kullanım dışıdır**; kesinlikle kullanılmaz.
- **Structured Output Sözdizimi (Mayıs 2026 sonrası):** `response_mime_type` alanı kaldırılmıştır; şema `response_format={"type": "text", "mime_type": "application/json", "schema": ...}` içinde verilmelidir.
- **Gizlilik Zorunluluğu:** Free Tier içerikleri ürün geliştirmede kullanılabilir. Finansal veriler için **Paid Tier** ve her çağrıda **`store=False`** kullanılması zorunludur *(Interactions varsayılan olarak `store=True` gelir; paid tier 55 gün tutar)*.

| Model ID | Kullanım Profili | Giriş *(Paid)* | Cached Giriş | Çıkış *(Paid)* | Bağlam / Max Çıkış |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `gemini-3.5-flash-lite` | Çıkarım, sınıflandırma, özet | \$0.30 | \$0.03 | \$2.50 | 1M / 65K |
| `gemini-helium` | Önerilen hızlı/ekonomik genel varsayılan | *AI Studio'da teyit* | *Teyit* | *Teyit* | 1M |
| `gemini-4-hydrogen` | Önceki hızlı genel amaçlı *(tercihen `gemini-helium`)* | \$1.50 | \$0.075 | \$7.50 | 1M |
| `gemini-3.8-flash` | **FİYAT UYARISI:** 31 Ara 2026'ya kadar \$0.75/\$3.75; **1 Oca 2027'de \$1.50/\$7.50** | \$0.75 → \$1.50 | \$0.075 → \$0.15 | \$3.75 → \$7.50 | 1M |
| `gemini-4-neon` | Hızlı uçtan uca frontier analiz | \$3.00 | \$0.15 | \$15.00 | 1M |
| `gemini-4-carbon` | En güçlü muhakeme (eskalasyon) | \$4.00 | \$0.20 | \$20.00 | 1M |
| `gemini-decision-2` | Opsiyonel kalibre kapalı küme karar (`v1beta`, `client.decisions.create`) | \$0.10 | — | \$0.00 | 262K / 0 |

### 1.3 Anthropic Claude API — `anthropic >= 2.25.0`
- **Önerilen API Yüzeyi:** Messages API (`output_config.format` ile JSON Schema)
- **Kritik SDK Detayı:** `2.x` çizgisinde katı şema ihlallerinde `schema_enforcement_failed` stop reason değeri kodda açıkça ele alınmalıdır.
- **Prompt Caching & Batch:** Cache okumaları maliyeti belirgin düşürür; Batch API asenkron işlerde %50 indirim sunar.

| Model ID | Kullanım Profili | Giriş | Cache Read | Çıkış |
| :--- | :--- | :--- | :--- | :--- |
| `claude-haiku-5-5` | Yüksek hacim, sınıflandırma *(≤100K)* | \$0.10 *(>100K: \$0.50)* | \$0.01 *(>100K: \$0.05)* | \$0.50 *(>100K: \$2.50)* |
| `claude-sonnet-5-6` | Hız/kalite dengeli analiz & ajanlar | \$2.00 | \$0.10 | \$10.00 |
| `claude-opus-5-6` | Ağır analiz & uzun muhakeme (1M ctx) | \$4.00 | \$0.20 | \$20.00 |
| `claude-fable-5-2` | Frontier muhakeme *(MVP'de gereksiz)* | \$8.00 | \$0.20 | \$40.00 |

---

## 2. Tespit Edilen Eski / Kullanım Dışı (Deprecated) Öğeler

| Eski Öğe | Durum | Önerilen Yerine Geçen |
| :--- | :--- | :--- |
| `gemini-4-argon` | Resmî `gemini-api-dev` rehberinde **deprecated** işaretli | `gemini-4-neon` veya `gemini-4-carbon` |
| `gemini-2.5-*`, `gemini-2.0-*`, `gemini-1.5-*` | Kullanım dışı / kapanıyor | `gemini-helium` / `gemini-3.5-flash-lite` |
| `google-generativeai` (Py) / `@google/generative-ai` (JS) | Legacy SDK — deprecated | `google-genai >= 3.11.1` / `@google/genai >= 3.8.0` |
| Gemini `response_mime_type` (Interactions) | Mayıs 2026 kırıcı değişikliğiyle kaldırıldı | `response_format: {type: "text", mime_type: "application/json", schema: ...}` |
| `gemini-3.8-flash` tanıtım fiyatı | **31 Aralık 2026** sonunda bitiyor (2× zam) | Yüksek hacimde `gemini-3.5-flash-lite` veya `gemini-helium` |

---

## 3. Sağlayıcı Seçimi ve Adaptör Mimarisi

1. **Tek Arayüz (`LLMProvider`):** Ajan kodu hiçbir sağlayıcı SDK'sını doğrudan import etmez.
2. **Aktif Geliştirme Tercihi (Ücretsiz Katman — Gemini Free Tier):**
   - Kullanıcı kararıyla yerel geliştirme ve sentetik testlerde **Google Gemini Free Tier** (`DEFAULT_LLM_PROVIDER=gemini`) varsayılan yapılmıştır.
   - Kullanılacak ücretsiz doğrulanmış modeller: **`gemini-3.5-flash-lite`** (Extraction, Categorization, Critic, Report) ve **`gemini-4-hydrogen`** (Analysis, Risk, Savings Coach). `gemini-4-neon` ve `gemini-4-carbon` Free Tier'da bulunmadığından kullanılmaz.
   - **Kritik Gizlilik Notu:** Free Tier içerikleri Google tarafından ürün geliştirme amacıyla kullanılabileceğinden bu katmanda **yalnızca sentetik test verisi** kullanılmalı; gerçek kullanıcı verisi içeren üretim ortamında **Paid Tier** + `store=False` zorunlu tutulmalıdır.
3. **Üretimde İkinci Sağlayıcı / Yedek:** FAZ 5 sonrasında **OpenAI** (`gpt-6-luna` + `gpt-6.2-sol` + `gpt-6.1-terra`) veya **Anthropic** (`claude-haiku-5-5` + `claude-sonnet-5-6`) adaptör olarak aynı `LLMProvider` arayüzüne eklenecektir.
4. **Anahtar Yoksa Güvenli Davranış:** Eksik API anahtarı uygulamanın ayağa kalkmasını engellemez; yalnızca o sağlayıcı seçildiğinde anlaşılır yapılandırma hatası (`PROVIDER_NOT_CONFIGURED`) döndürür.

---

## 4. SDK Kullanım Kalıpları (Referans)

```python
# OpenAI (Responses API - Structured Output)
resp = client.responses.parse(
    model=settings.openai_model_extraction,
    input=messages,
    text_format=ExtractionResult,
)
parsed = resp.output_parsed

# Google Gemini (Interactions API v1 - Privacy-Safe Structured Output)
interaction = genai_client.interactions.create(
    model=settings.gemini_model_extraction,
    input=prompt_payload,
    store=False,  # Zorunlu: finansal veri saklama opt-out
    response_format={
        "type": "text",
        "mime_type": "application/json",
        "schema": ExtractionResult.model_json_schema(),
    },
)
parsed = ExtractionResult.model_validate_json(interaction.output_text)

# Anthropic (Messages API v2.25+ - stop_reason kontrolü zorunlu)
# output_config.format ile şema zorlanır; stop_reason == "schema_enforcement_failed" yakalanır.
```

---

## 5. Maliyet Bütçesi, Retry ve Smoke Test Kontrol Listesi

- **İş Başına Maksimum Çağrı Bütçesi:** Standart akışta 1× Extraction, 1× Categorization, 1× Analysis, 1× Risk, 1× Savings Coach, 1× Critic (+ gerekirse max 1× revizyon) ve 1× Report özet çağrısı.
- **Retry Politikası:**
  - Ağ hatası / `5xx`: En fazla 2 deneme, exponential backoff + jitter.
  - Rate limit (`429`): `Retry-After` başlığına uyulur.
  - Bozuk JSON / `schema_enforcement_failed`: 1 kez schema repair denemesi, başarısızsa `needs_review`.
  - `401`/`403` veya geçersiz model ID: **Retry yapılmaz**, açık hata loglanır (anahtar loglanmadan).
- **Sağlayıcı Smoke Testi (FAZ 5 Öncesi):** Her aktif anahtar için model listeleme, Türkçe kısa JSON structured output testi, `store=False` doğrulaması ve token kullanım sayacı doğrulaması.
- **Harcama Limiti:** Tüm sağlayıcı panellerinde aylık bütçe limiti ve e-posta uyarısı aktif edilmelidir.
