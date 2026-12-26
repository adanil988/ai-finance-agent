# MODEL_MATRIX.md — Geliştirme ve Çalışma Zamanı Model Eşleştirmesi

> **Son Doğrulama:** 26 Aralık 2026  
> **Kritik Ayrım:** **Tablo 1** projeyi Antigravity'de geliştiren ajanların modelleridir. **Tablo 2** ise ürün canlıya çıktığında son kullanıcı verilerini işleyen API sağlayıcı modelleridir. Bu iki katman kesinlikle birbirine karıştırılmamalıdır.

---

## Tablo 1 — Antigravity Geliştirme Modelleri (Build-Time)

*Görev karmaşıklığına göre model yönlendirme ilkesi uygulanmıştır; her görevde en pahalı model kullanılmaz.*

| Ajan | Rol | Seçilen Antigravity Modeli | Alternatif / Yedek Model | Seçim Gerekçesi |
| :--- | :--- | :--- | :--- | :--- |
| **AGENT 0** | Chief Architect / Orchestrator | **Gemini Neon (High)** *(mevcut oturum)* | **Orchestrator (Carbon)** | Yüksek reasoning, uzun bağlam, çok dosyalı mimari tutarlılık ve hızlı faz koordinasyonu |
| **AGENT 1** | AI Research & Model Specialist | **Gemini Neon (High)** | **Gemini Helium (High)** | Resmî dokümantasyon sentezi, model/fiyat karşılaştırması ve deprecation tespiti |
| **AGENT 2** | Backend & Database Specialist | **Gemini Neon (High)** | **Gemini Carbon (Medium)** | FastAPI, Supabase PostgreSQL şeması, RLS politikaları ve deterministik `Decimal` finans mantığı |
| **AGENT 3** | Multi-Agent AI Engineer | **Gemini Carbon (High)** | **Gemini Neon (XHigh)** | Karmaşık LangGraph state machine, prompt injection savunması ve çoklu sağlayıcı adaptör tasarımı |
| **AGENT 4** | Frontend & UI/UX Specialist | **Gemini Helium (High)** | **Gemini Neon (Medium)** | Next.js App Router, Tailwind v4, shadcn/ui ve Türkçe responsive bileşenlerde hız/kalite dengesi |
| **AGENT 5** | DevOps & Security Engineer | **Gemini Carbon (Medium)** | **Gemini Neon (High)** | RLS/IDOR/CORS/CSP güvenlik denetimi, Vercel mimarisi ve CI/CD risk analizi |
| **AGENT 6** | QA & Test Engineer | **Gemini Helium (Medium)** | **Gemini Helium (Low)** | Unit/integration/E2E test otomasyonu ve eval veri seti üretiminde hızlı ve ekonomik çalışma |

> *Not: Antigravity model adları mevcut `invoke_subagent` / oturum seçeneklerine göre atanmıştır. Herhangi bir model kota/erişim sınırına takılırsa tabloda belirtilen yedek modele geçilir ve `STATUS.md` dosyasında raporlanır.*

---

## Tablo 2 — Ürün İçi Çalışma Zamanı API Modelleri (Runtime)

*Tüm değerler 26 Aralık 2026 itibarıyla resmî dokümantasyonlardan doğrulanmıştır (fiyatlar USD / 1M token). Google Gemini için **Paid Tier + `store=False`** zorunludur.*

| Runtime Bileşeni | Karmaşıklık / Maliyet Profili | OpenAI *(Responses API)* | Google Gemini *(Interactions API)* | Anthropic *(Messages API)* |
| :--- | :--- | :--- | :--- | :--- |
| **Extraction Agent** | Yüksek hacim, düşük maliyet, katı JSON | `gpt-6-luna` (\$0.10 / \$0.50) | `gemini-3.5-flash-lite` (\$0.30 / \$2.50) | `claude-haiku-5-5` (\$0.10 / \$0.50 ≤100K) |
| **Categorization Agent** | Kapalı küme sınıflandırma, hızlı | `gpt-6-luna` (\$0.10 / \$0.50) | `gemini-3.5-flash-lite` (\$0.30 / \$2.50) *(veya opsiyonel `gemini-decision-2` v1beta: \$0.10 / \$0.00)* | `claude-haiku-5-5` (\$0.10 / \$0.50 ≤100K) |
| **Finance Engine** | **Sıfır LLM / Deterministik** | **Kullanılmaz (Python `Decimal`)** | **Kullanılmaz (Python `Decimal`)** | **Kullanılmaz (Python `Decimal`)** |
| **Financial Analysis Agent** | Dengeli yorumlama & içgörü | `gpt-6.2-sol` (\$2.00 / \$10.00) | `gemini-helium` *(önerilen hızlı/ekonomik)* veya `gemini-4-neon` (\$3.00 / \$15.00) | `claude-sonnet-5-6` (\$2.00 / \$10.00) |
| **Risk & Anomaly Agent** | Kanıtlı mantık & eşik kontrolü | `gpt-6.2-sol` (\$2.00 / \$10.00) | `gemini-4-neon` (\$3.00 / \$15.00) | `claude-sonnet-5-6` (\$2.00 / \$10.00) |
| **Savings Coach Agent** | Gerçekçi aksiyon & önceliklendirme | `gpt-6.2-sol` (\$2.00 / \$10.00) | `gemini-4-neon` (\$3.00 / \$15.00) | `claude-sonnet-5-6` (\$2.00 / \$10.00) |
| **Critic / QA Agent** | Hızlı doğrulama & kural denetimi | `gpt-6.1-terra` (\$1.00 / \$5.00) | `gemini-helium` *(veya kural tabanlı + `gemini-3.5-flash-lite`)* | `claude-sonnet-5-6` (\$2.00 / \$10.00) *(daha ekonomik alternatif: `claude-haiku-5-5`)* |
| **Report Summary** | Kısa Türkçe özet metin | `gpt-6.1-terra` (\$1.00 / \$5.00) | `gemini-3.5-flash-lite` (\$0.30 / \$2.50) | `claude-haiku-5-5` (\$0.10 / \$0.50 ≤100K) |
| **Zor Eskalasyon *(Opsiyonel)*** | Yalnızca yüksek belirsizlikte | `gpt-6.3-astra` (\$8.00 / \$40.00) | `gemini-4-carbon` (\$4.00 / \$20.00) | `claude-opus-5-6` (\$4.00 / \$20.00) |

---

## Maliyet Kontrol ve Yönlendirme Notları

1. **MVP Stratejisi:** Tek bir birincil sağlayıcı ile başlayıp (`DEFAULT_LLM_PROVIDER`) FAZ 5'te ikinci sağlayıcıyı yedek olarak ekleyin.
2. **Gemini `gemini-helium` Fiyat Doğrulaması:** Resmî rehberlerde önerilen hızlı/ekonomik varsayılan olmakla birlikte, üretim geçişi öncesinde Google AI Studio Paid Tier faturalama ekranından kesin birim fiyatı teyit edilmelidir.
3. **Kullanım Dışı Modeller:** `gemini-4-argon`, `gemini-2.5-*`, `gemini-2.0-*`, `gemini-1.5-*` ve legacy SDK'lar (`google-generativeai`) **hiçbir ortam değişkeninde kullanılmayacaktır**.
4. **Fiyat Uyarısı:** `gemini-3.8-flash` tanıtım fiyatı **31 Aralık 2026**'da sona ermekte olup 1 Ocak 2027'de iki katına (`\$1.50 / \$7.50`) çıkmaktadır.
