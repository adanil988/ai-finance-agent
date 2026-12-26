# DECISIONS.md — Mimari Karar Kayıtları (ADR)

> **Tarih:** 26 Aralık 2026  
> **Durum:** FAZ 0 İlk Mimari Kararlar (Kullanıcı Onayı Bekleniyor)

## Özet Tablo

| ID | Karar | Durum | Tarih |
| :--- | :--- | :--- | :--- |
| ADR-001 | Monorepo yöneticileri: `pnpm` workspace + Python `uv` | Önerildi | 2026-12-26 |
| ADR-002 | Frontend: Next.js 16.5 App Router on Node.js 26 LTS (Edge runtime yasak) | Önerildi | 2026-12-26 |
| ADR-003 | Backend + Orkestrasyon: FastAPI/LangGraph + Seçenek A → B (Vercel Workflows v5) | Önerildi | 2026-12-26 |
| ADR-004 | Deterministik Finance Engine (`BIGINT amount_minor` + Python `Decimal`) | Kabul Edildi *(Şartname)* | 2026-12-26 |
| ADR-005 | Sağlayıcıdan bağımsız `LLMProvider` Adaptörü + Paid Tier & `store=False` | Kabul Edildi *(Şartname)* | 2026-12-26 |
| ADR-006 | Model Yaşam Döngüsü: `gemini-4-argon` kullanım dışı & `gemini-3.8-flash` 2027 fiyat artışı | Doğrulandı | 2026-12-26 |
| ADR-007 | Supabase yeni anahtar modeli (`Publishable`/`Secret`) + zorunlu RLS | Önerildi | 2026-12-26 |
| ADR-008 | Geliştirme (Antigravity) ve Ürün (Runtime API) modellerinin kesin ayrımı | Kabul Edildi *(Şartname)* | 2026-12-26 |
| ADR-009 | KVKK veri minimizasyonu, PII maskeleme ve finansal tavsiye sınırı | Kabul Edildi *(Şartname)* | 2026-12-26 |
| ADR-010 | Asenkron Job + İdempotency + Sınırlı Critic Retry Politikası | Kabul Edildi *(Şartname)* | 2026-12-26 |
| ADR-011 | FAZ 0 Onayı: Şartname dosya adı korunması & Gemini Free Tier (geliştirme) | Kabul Edildi | 2026-12-26 |
| ADR-012 | Next.js 16 `proxy.ts` + Supabase `getClaims()` + JWKS FastAPI JWT & `private` şema trigger | Kabul Edildi | 2026-12-26 |
| ADR-013 | Float'sız Türkçe para ayrıştırıcısı (`BIGINT` minor unit) & çapraz kategori sahiplik RLS'i | Kabul Edildi | 2026-12-26 |
| ADR-014 | Deterministik Finance Engine: `Decimal` `ROUND_HALF_UP`, para birimi izolasyonu & sıfır halüsinasyon trend kuralı | Kabul Edildi | 2026-12-26 |
| ADR-015 | `LLMProvider` adaptörü: Gemini `store=False`, OpenAI `responses.parse`, 1 kez JSON repair & sır maskeleme | Kabul Edildi | 2026-12-26 |
| ADR-016 | Prompt Manager & Extraction Agent: PII maskeleme, delimiter izolasyonu & deterministik guardrails | Kabul Edildi | 2026-12-26 |
| ADR-017 | Canonical 17 kategori sözlüğü, `category_overrides` RLS tablosu & kullanıcı düzeltmesi önceliği | Kabul Edildi | 2026-12-26 |
| ADR-018 | LangGraph `StateGraph` Orkestratörü, `analysis_jobs`/`results`/`agent_runs` RLS & pause/resume | Kabul Edildi | 2026-12-26 |
| ADR-019 | FAZ 9 ajanları (Analysis/Risk/Savings/Critic), trend/tavsiye engeli & kalan 5 RLS tablosu | Kabul Edildi | 2026-12-26 |
| ADR-020 | İki aşamalı CSV importer (formül enjeksiyon koruması) & Türkçe TTF `fpdf2` PDF motoru | Kabul Edildi | 2026-12-26 |
| ADR-021 | FastAPI v1 API katmanı, kayan pencere rate limit (429), güvenlik başlıkları & BFF proxy | Kabul Edildi | 2026-12-26 |
| ADR-022 | Next.js 16.5 tam arayüz (Recharts, CSP, 7 panel ekranı) & KVKK export/delete | Kabul Edildi | 2026-12-26 |
| ADR-023 | Vercel Production config (`fra1`, Node 26 + Python 3.13), GitHub CI & 52 TR eval QA | Kabul Edildi | 2026-12-26 |
| ADR-024 | Sıfır API anahtarlı varsayılan `LocalLLMProvider` (Türkçe kural/NLP motoru, `local`) | Kabul Edildi | 2026-12-26 |

---

## Detaylı Karar Kayıtları

### ADR-001: Monorepo Paket Yöneticileri (`pnpm` + `uv`)
- **Bağlam:** Tek repo içinde Next.js frontend ve Python FastAPI backend birlikte geliştirilecek.
- **Karar:** JS/TS tarafında `pnpm` workspace, Python tarafında `uv` kullanılacak; `poetry`/`pip` ve `npm`/`yarn` aynı serviste karıştırılmayacak.
- **Not:** Mevcut Windows ortamında `pnpm` ve `uv` henüz kurulu değildir ve PowerShell ExecutionPolicy `.ps1` betiklerini engellemektedir; FAZ 1 başında `npm.cmd` veya `corepack` üzerinden kurulum yapılacaktır.

### ADR-002: Next.js 16.5 & Node.js 26 LTS (Edge Runtime Kullanılmayacak)
- **Bağlam:** Next.js 16.3+ sürümünden itibaren `runtime = 'edge'` kaldırılmıştır; Vercel Node.js 26 LTS'yi varsayılan çalışma zamanı yapmıştır.
- **Karar:** Tüm route handler ve SSR sayfaları varsayılan Node.js 26 LTS (Fluid Compute) üzerinde çalışacak; `export const runtime = 'edge'` hiçbir dosyada tanımlanmayacaktır. Streaming/SSE yerel olarak Node.js'te çalışır.

### ADR-003: Vercel Dağıtım Stratejisi (Seçenek A MVP → Seçenek B Vercel Workflows v5)
- **Bağlam:** Çok ajanlı LangGraph zincirleri LLM gecikmesine ve kullanıcı onay beklemesine (`needs_input`) tabidir. Vercel Python runtime 3.13'ü ve 300 sn varsayılan timeout'u destekler; HTTP gövde limiti 4.5 MB'dır.
- **Karar:**
  - MVP aşamasında Next.js + FastAPI (Vercel Services Beta veya iki ayrı Vercel projesi) ile sade başlanacak.
  - Uzun süren / insan onaylı iş akışlarında **Vercel Workflows v5 (`workflow@latest`, GA)** katmanına geçilecek (`"use workflow"` / `"use step"` + `createHook` / `resumeHook`).
  - CSV/PDF dosya transferleri Vercel fonksiyon gövdesinden değil, **Supabase Storage signed URL** ile yürütülecek.
- **Gerekçe:** Beta servis bağımlılığını en aza indirirken crash-safe, yeniden başlatılabilir üretim kalitesinde akış elde edilir.

### ADR-004: Deterministik Finance Engine (`amount_minor` + `Decimal`)
- **Bağlam:** LLM'ler aritmetik işlemlerde hata yapabilir; binary `float` para hesaplarında yuvarlama sapmasına yol açar.
- **Karar:** Tüm tutarlar veritabanında ve API'de `BIGINT` (`amount_minor`, TRY için kuruş) olarak taşınacak; tüm hesaplamalar Python `Decimal` ile yapılacaktır. LLM yalnızca ham metinden kalem ayıklama, kategori önerisi ve açıklama/yorum üretir.

### ADR-005: `LLMProvider` Adaptörü ve Gizlilik Varsayılanları
- **Bağlam:** Tek bir LLM sağlayıcısına kilitlenmek maliyet, erişilebilirlik ve kesinti riski doğurur. Ayrıca Google Gemini Free Tier gönderilen içerikleri ürün geliştirme için kullanabilir.
- **Karar:** Tüm ajanlar `LLMProvider` arayüzü üzerinden çalışacak; model kimlikleri yalnızca ortam değişkenlerinden okunacak; anahtar eksikse sessiz fallback yerine açık yapılandırma hatası verilecek. Google Gemini yalnızca **Paid Tier** ve `store=False` ile çağrılacaktır.

### ADR-006: Doğrulanmış Model Yaşam Döngüsü ve Fiyatlandırma Uyarısı
- **Bağlam:** Proje şartnamesinde yer alan `gemini-4-argon`, güncel resmî `gemini-api-dev` rehberinde **deprecated** olarak işaretlenmiştir; ayrıca `gemini-3.8-flash` tanıtım fiyatı **31 Aralık 2026**'da sona ermektedir (`\$0.75/\$3.75` → `\$1.50/\$7.50` / 1M token, 1 Ocak 2027).
- **Karar:**
  - `gemini-4-argon` yerine **`gemini-4-neon`** (dengeli üst seviye) veya **`gemini-4-carbon`** (derin muhakeme) kullanılacak.
  - `gemini-3.8-flash` yerine maliyet optimizasyonlu birincil varsayılan olarak **`gemini-3.5-flash-lite`** (çıkarım/sınıflandırma) ve **`gemini-helium`** (genel amaçlı hızlı/ekonomik) değerlendirilecektir.

### ADR-007: Supabase Yeni Anahtar Modeli ve Zorunlu RLS
- **Bağlam:** Supabase artık `Publishable Key` ve `Secret Key` ayrımını önermektedir.
- **Karar:** Frontend'e yalnızca `NEXT_PUBLIC_SUPABASE_URL` ve `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` verilecek; `SUPABASE_SECRET_KEY` sunucu tarafında tutulacak ve normal kullanıcı isteklerinde RLS bypass için kullanılmayacaktır. Her kullanıcı tablosunda RLS zorunlu olup CI'da çapraz kullanıcı (A vs B) izolasyon testi koşacaktır.

### ADR-008: Geliştirme ve Ürün Modellerinin Ayrımı
- **Bağlam:** Antigravity'de kod/analiz üreten modeller ile son kullanıcı isteklerini işleyen OpenAI/Gemini/Anthropic API modelleri iki farklı katmandır.
- **Karar:** Bu iki eşleştirme `MODEL_MATRIX.md` içinde ayrı tablolarda tutulacak ve birbirine karıştırılmayacaktır.

### ADR-009: KVKK, PII Minimizasyonu ve Finansal Tavsiye Sınırı
- **Karar:** Kişisel tanımlayıcı veriler (ad, e-posta, IBAN, kart, kimlik no) LLM'ye gönderilmeyecektir. Tüm analiz ve PDF çıktılarında "AI tarafından oluşturuldu" etiketi ve lisanslı finansal danışmanlık olmadığına dair açık uyarı yer alacaktır. Canlı çıkış öncesi hukuk uzmanıyla KVKK değerlendirmesi zorunludur.

### ADR-010: Asenkron Analiz İş Akışı ve Sınırlı Retry Politikası
- **Karar:** `POST /api/v1/analysis` işi kuyruğa alır ve anında `job_id` döndürür. Sonsuz retry yasaktır: geçici ağ hatalarında sınırlı exponential backoff, bozuk JSON'da 1 kez schema repair, Critic reddinde en fazla 1 revizyon denemesi yapılır; yetkisiz anahtar (`401/403`) veya geçersiz model ID durumunda retry yapılmaz.

### ADR-011: FAZ 0 Kullanıcı Onayları ve Geliştirme İçin Gemini Free Tier
- **Bağlam:** Kullanıcı FAZ 0 raporunu onayladı, ana şartname dosyasının aynı adla (`AI_Finance_Agent_Antigravity_Proje_Plani.md`) kalmasını ve LLM sağlayıcısında ücretsiz katman kullanılmasını istedi.
- **Karar:**
  - `AI_Finance_Agent_Antigravity_Proje_Plani.md` dosyası kopyalanmayacak/yeniden adlandırılmayacak.
  - Yerel geliştirme ve sentetik testler için `DEFAULT_LLM_PROVIDER=gemini` (Google Gemini Free Tier) kullanılacak:
    - `gemini-3.5-flash-lite` (Free Tier: ücretsiz) → Extraction, Categorization, Critic, Report
    - `gemini-4-hydrogen` (Free Tier: ücretsiz) → Financial Analysis, Risk, Savings Coach
    - *(`gemini-4-neon` ve `gemini-4-carbon` yalnızca Paid Tier'da mevcuttur; Free Tier ayarlarında kullanılmaz.)*
  - `GEMINI_STORE_INTERACTIONS=false` varsayılanı korunacak.
- **Gizlilik / Güvenlik Sınırı:** Google Gemini Free Tier gönderilen içeriklerin Google tarafından ürün geliştirmede kullanılmasına izin verir. Bu nedenle Free Tier **yalnızca geliştirme ve sentetik veri** içindir; gerçek kullanıcı finans verilerinin işlendiği üretim ortamında **Paid Tier** (ve KVKK hukuk incelemesi) zorunludur.

### ADR-012: Next.js 16 `proxy.ts`, Supabase `getClaims()` ve FastAPI JWKS Doğrulaması
- **Bağlam:** Next.js 16'da `middleware.ts` kullanımdan kaldırılıp `proxy.ts` konvansiyonuna geçilmiştir. Supabase'de ham cookie oturumuna güvenmek spoof riski taşır; ayrıca `SECURITY DEFINER` fonksiyonlarının `public` şemada kalması açık RPC riski doğurur.
- **Karar:**
  - İstemci oturum yenileme ve `/dashboard` koruması `apps/web/src/proxy.ts` içinde `supabase.auth.getClaims()` ile yürütülecek; Server Component layout içinde ikinci kez `getClaims()` kontrolü yapılacak (defense in depth).
  - FastAPI backend, Supabase `/{url}/auth/v1/.well-known/jwks.json` üzerinden asimetrik JWT (`ES256`/`RS256`) doğrulayacak; `user_metadata` hiçbir yetkilendirme kararında kullanılmayacak.
  - `private.handle_new_user()` trigger fonksiyonu `SECURITY DEFINER`, `set search_path = ''` ve `private` şemada tutulacak; `PUBLIC, anon, authenticated` rollerinden `EXECUTE` yetkisi geri alınacak.
  - `public.profiles` tablosunda `ENABLE` + `FORCE ROW LEVEL SECURITY`, `(select auth.uid()) = id` initPlan sarmalı ve `UPDATE` için hem `USING` hem `WITH CHECK` zorunludur.

### ADR-013: Float'sız Türkçe Para Ayrıştırma ve Çapraz Kategori Sahiplik RLS'i
- **Bağlam:** Kullanıcılar `1.250,50`, `52.000`, `450,5` gibi Türkçe para formatlarını girebilir. `parseFloat` ve ondalık çarpma yuvarlama hatasına yol açar; ayrıca bir kullanıcının işlemine başka bir kullanıcının özel `category_id` değerini bağlaması veri sızıntısı/BOLA riski yaratır.
- **Karar:**
  - `packages/shared-contracts/src/money.ts` saf metin/tam sayı matematiğiyle kuruş (`BIGINT`) dönüşümü yapar; binary `float` kullanılmaz.
  - `transactions` ve `budgets` tablolarındaki `INSERT`/`UPDATE` RLS politikaları `category_id` varsa bunun ya sistem kategorisi (`is_system = true`) ya da oturum sahibinin kendi kategorisi (`user_id = (select auth.uid())`) olmasını veritabanı düzeyinde zorunlu kılar.

### ADR-014: Deterministik Finance Engine Kuralları
- **Karar:**
  - Tüm hesaplamalar `int` (minor unit) ve `decimal.Decimal` (`ROUND_HALF_UP`, `0.01` hassasiyet) ile yapılır; `float` girdi veya çıktı kesinlikle yoktur.
  - Farklı para birimleri asla sessizce toplanmaz; hedef `currency` dışındaki kayıtlar `excluded_other_currency_count` alanında raporlanır.
  - Sıfıra bölme durumlarında oran alanları `None` döner.
  - Önceki dönem verisi boşsa `has_previous_period=False` ve tüm değişim alanları `None` döner; böylece sonraki LLM ajanları veri dışı trend uyduramaz.
  - Hedef aylık birikim gereksinimi tam sayı yukarı yuvarlama (`ceil_div_minor`) ile hesaplanır.

### ADR-015: Sağlayıcıdan Bağımsız `LLMProvider` Adaptör Katmanı
- **Karar:**
  - Ajan kodu hiçbir zaman `google-genai` veya `openai` SDK'larını doğrudan import etmez; tüm yapılandırılmış çağrılar `LLMProvider` protokolünden geçer.
  - Gemini Interactions API (`google-genai 3.12.0`) ve OpenAI Responses API (`openai 3.76.1`) varsayılan olarak **`store=False`** ile çağrılır.
  - Bozuk JSON veya Pydantic doğrulama hatasında en fazla **1 kez** şema onarım çağrısı yapılır; hâlâ geçersizse `LLMSchemaValidationError` fırlatılır.
  - `401/403` ve `404` (geçersiz model ID) hatalarında **asla retry veya sessiz fallback yapılmaz**. Fallback yalnızca geçici sağlayıcı kesintilerinde (`429`, `5xx`, timeout) devreye girer.
  - Tüm hata mesajları ve loglar API anahtarları / Bearer token'lar için `sanitize_error_message` ile maskelenir.

### ADR-016: Prompt Manager ve Extraction Agent Güvenlik Katmanı
- **Karar:**
  - Tüm prompt şablonları versiyonlu olarak `app/prompts/` altında tutulur (`PROMPT_SYSTEM_VERSION="1.0.0"`, `EXTRACTION_PROMPT_VERSION="1.0.0"`).
  - Kullanıcı metni ve netleştirme yanıtları LLM'ye gitmeden önce deterministik `redact_pii_for_llm` ile taranarak e-posta, Türk IBAN, 16 haneli kart, Türk GSM numarası ve 11 haneli TCKN desenleri maskelenir.
  - Güvenilmeyen metin `<UNTRUSTED_USER_DATA>` / `<USER_CLARIFICATION_ANSWERS>` sınır etiketleriyle ayrılır ve kapanış etiketi kaçış (`[ESCAPED_CLOSE_TAG]`) koruması uygulanır; Türkçe/İngilizce prompt injection ifadeleri deterministik olarak işaretlenir.
  - `ExtractionAgent` yalnızca `LLMProvider` protokolünü kullanır (doğrudan SDK importu yasak); boş girdide LLM çağrısı yapmadan kısa devre olur.
  - Model atlasa bile deterministik `_apply_extraction_guardrails` eksik tutar/para birimi/tarih, yaklaşık tutar, duplicate adayları (`(kind, normalized_description, amount_minor, currency, occurred_date)`) ve düşük güven skorlarını (`< 0.75`) yakalayarak tekilleştirilmiş Türkçe netleştirme sorusu üretir.
  - Telemetri (`AgentRunTelemetry`) ve loglarda ham kullanıcı metni yerine yalnızca SHA-256 `input_hash` ve güvenli metadata saklanır.

### ADR-017: Standart Kategori Sözlüğü ve Kalıcı Kullanıcı Kategori Düzeltmesi
- **Karar:**
  - Supabase'de seed edilen 17 standart Türkçe kategori (`app/finance/categories.py`) tek doğruluk kaynağı olarak sabitlenir; `ExtractionAgent` prompt'undaki slug listesi bu sözlükle birebir hizalanır.
  - Kullanıcının yaptığı kategori düzeltmeleri `public.category_overrides` tablosunda (`(user_id, normalized_pattern)` benzersiz anahtarıyla, `ENABLE` + `FORCE RLS` ve çapraz kategori sahiplik kontrolüyle) kalıcı olarak saklanır.
  - `CategorizationAgent`, her item için önce `override_store` kaydını kontrol eder; eşleşen kayıtlar `assigned_by="user_override"`, `confidence=Decimal("1.00")`, `needs_user_review=False` ile uygulanır. Tüm item'lar override ile çözülürse LLM çağrısı yapılmaz (`short_circuited=True`).
  - LLM çıktısında işlem açıklaması alanı yer almaz; `original_description` her zaman ham girdiden birebir korunur ve LLM'ye yalnızca PII maskeli metin `<UNTRUSTED_TRANSACTION_ITEMS>` etiketi içinde gönderilir.
  - Bilinmeyen slug, tür uyumsuzluğu (`income` → `groceries` vb.), eksik LLM ataması veya yapılandırılabilir güven eşiğinin altındaki (`< 0.75`, `CATEGORIZATION_CONFIDENCE_THRESHOLD`) çıktılar deterministik olarak `other` + `needs_user_review=True` + `assigned_by="fallback_other"` olarak işaretlenir; LLM yüksek güvenle `other` seçse dahi kullanıcı incelemesi istenir.

### ADR-018: LangGraph `StateGraph` Orkestratörü ve İş Akışı Kalıcılığı
- **Karar:**
  - `langgraph==1.3.6` üzerinde deterministik `StateGraph(AnalysisState)` kurulmuştur: `extraction → (clarification_pause | categorization) → finance_engine → analysis → risk → savings → critic → (revision | clarification_pause | report) / failure`.
  - Her node (`WorkflowNodes`) tek başına unit-test edilebilir, sınırlı retry'lıdır ve hata anında `failure` node'una geçerken önceki adımların ürettiği `extracted_items`, `categorized_items` ve `metrics` alanlarını korur (durum kaybolmaz).
  - Clarification gerektiğinde (`needs_input`) graf `MemorySaver` checkpointer'ında `thread_id=str(job_id)` anahtarıyla durur ve yalnızca aynı `user_id` sahibi `resume_with_clarifications` çağırdığında kaldığı yerden devam eder.
  - Critic revizyonu sonsuz döngüyü önlemek amacıyla en fazla `max_revisions=1` ile sınırlıdır; hâlâ `needs_revision` gelirse `critic_status="needs_review"` ve `needs_user_review=True` olarak işaretlenip rapor üretilir.
  - Supabase'de `analysis_jobs`, `analysis_results` ve `agent_runs` tabloları `ENABLE` + `FORCE RLS`, `(user_id, idempotency_key)` benzersizliği ve çapraz `job_id` sahiplik kontrolüyle oluşturulmuştur.
  - `app/repositories/__init__.py`, dairesel import'u önlemek için `analysis_jobs` modülünü eager re-export etmez (`app.repositories.analysis_jobs` doğrudan import edilir).

### ADR-019 → ADR-023: Tam Ürün Teslim Kararları (FAZ 9–17)
- **ADR-019 (FAZ 9):** Analysis, Risk, Savings Coach ve Critic ajanları sıfır `float` ve SDK izolasyonuyla eklendi. `has_previous_period=False` iken trend iddiaları deterministik olarak düşürülür; yatırım/kredi/vergi tavsiyesi ve yargılayıcı ifadeler filtrelenir; tasarruf etki tahmini `non_essential_expense_minor` ile sınırlanır. Kalan 5 tablo (`recommendations`, `imports`, `reports`, `user_consents`, `audit_events`) `FORCE RLS` ile canlı Supabase'e uygulandı.
- **ADR-020 (FAZ 12–13):** CSV importer 4 MB / 2.000 satır sınırı, TR/EN float'sız para ayrıştırma, formül enjeksiyonu nötralizasyonu ve açık onaylı commit ile çalışır. PDF raporlama `fpdf2==2.9.0` ile deterministik sayılardan, Unicode TTF Türkçe desteğiyle ve HMAC-SHA256 kısa süreli imzalı indirme token'ıyla üretilir.
- **ADR-021 (FAZ 10):** Tüm `/api/v1/*` endpoint'leri JWKS JWT doğrulaması, kullanıcı sahiplik/IDOR koruması, kayan pencere rate limit (`HTTP 429` + `Retry-After`) ve güvenlik başlıklarıyla sunulur.
- **ADR-022 (FAZ 11 & 14):** Frontend yalnızca sunucu-içi Next.js BFF (`/api/ai/*`) üzerinden backend'e konuşur; CSP ve güvenlik başlıkları `next.config.ts` içinde tanımlıdır; `runtime = 'edge'` hiçbir dosyada kullanılmaz. KVKK JSON export ve hesap silme akışları aktiftir.
- **ADR-023 (FAZ 15–17):** 52 sentetik Türkçe vakalık eval seti, eş zamanlı 10 iş testi, statik secret/edge taraması, Vercel `fra1` yapılandırmaları, GitHub Actions CI pipeline ve `README.md` teslim edildi.
- **ADR-024 (Sıfır API Anahtarı Varsayılanı):** Kullanıcı talebiyle `DEFAULT_LLM_PROVIDER` varsayılanı `local` (`LocalLLMProvider`) olarak güncellendi. Tüm 7 LangGraph ajanı (`extraction`, `categorization`, `analysis`, `risk`, `savings`, `critic` + deterministik `FinanceEngine` ve `Report`) harici API anahtarı ve ücret gerektirmeden çalışır; istendiğinde yalnızca ortam değişkeni değiştirilerek `gemini` veya `openai` sağlayıcılarına geçiş yapılabilir.
