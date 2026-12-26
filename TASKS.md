# TASKS.md — Fazlara ve Ajanlara Göre Görev Planı

> **Güncelleme:** 26 Aralık 2026  
> **Kural:** Kullanıcı onayı olmadan bir sonraki faza geçilmez. Her faz bitiminde test sonuçları `STATUS.md` dosyasına kaydedilir.

---

## FAZ 0 — Proje Keşfi, Ekip Kurulumu ve Teknik Kararlar *(Mevcut Faz)*

- [x] Proje klasörünün ve mevcut şartnamenin (`AI_Finance_Agent_Antigravity_Proje_Plani.md`) tamamen incelenmesi — *AGENT 0*
- [x] Yerel geliştirme ortamının denetlenmesi (`git`, `python`, `node`, `npm`, eksik CLI'lar) — *AGENT 0*
- [x] 6 uzman subagent tipinin Antigravity'de (`define_subagent`) tanımlanması — *AGENT 0*
- [x] Güncel teknoloji sürümleri ve Vercel/Supabase mimari doğrulaması — *AGENT 0 / AGENT 1 / AGENT 5*
- [x] OpenAI, Google Gemini ve Anthropic Claude model, fiyat ve deprecation doğrulaması — *AGENT 0 / AGENT 1*
- [x] 8 temel proje dokümanının oluşturulması (`AGENTS.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `MODEL_MATRIX.md`, `API_STRATEGY.md`, `TASKS.md`, `STATUS.md`, `.env.example`) — *AGENT 0*
- [x] `AI_Finance_Agent_Antigravity_Proje_Plani.md` dosyasının aynı adla korunmasına karar verildi — *Kullanıcı Onayı*
- [x] `pnpm` (`12.31.0`) ve `uv` (`0.14.0`) kurulumları tamamlandı
- [x] Birincil geliştirme LLM katmanı: **Google Gemini Free Tier** (`gemini-3.5-flash-lite` + `gemini-4-hydrogen`, `store=False`) — *ADR-011*
- [x] FAZ 0 raporunun onaylanması
- [ ] **Kullanıcı Aksiyonu (FAZ 2 / FAZ 5 / FAZ 16):** Supabase projesi bağlantısı, Google AI Studio ücretsiz Gemini API key, GitHub remote ve Vercel proje bağlantısı

## FAZ 1 — Monorepo ve Geliştirme Ortamı *(Tamamlandı — Onay Bekleniyor)*

- [x] `git init`, `.gitignore`, `pnpm-workspace.yaml`, `package.json`, `.prettierrc`, `packages/shared-contracts/` — *AGENT 5*
- [x] `apps/web/` Next.js `16.5.2`, TypeScript strict, Tailwind CSS `4.3.5`, shadcn/ui, `/api/health`, Vitest smoke test — *AGENT 4*
- [x] `services/ai-backend/` Python `3.13.16`, `uv`, FastAPI `0.168.5`, Pydantic `2.14.4`, `GET /api/v1/health`, standart hata zarfı, Pytest smoke test — *AGENT 2*
- [x] `pnpm lint`, `mypy`, `ruff`, `pnpm build` ve canlı HTTP 200 smoke testleri — *AGENT 5 & AGENT 6*
- [x] FAZ 1 onaylandı

## FAZ 2 — Supabase ve Kimlik Doğrulama *(Tamamlandı — Onay Bekleniyor)*

- [x] Ücretsiz Supabase projesi (`ai-finance-agent`, `eu-central-1`, `ACTIVE_HEALTHY`) oluşturuldu ve local `.env` / `.env.local` (gitignored) bağlandı — *AGENT 5*
- [x] `profiles` tablosu, `private.handle_new_user()` trigger'ı, `FORCE RLS` politikaları (`20261226000001_create_profiles_and_rls.sql`) ve advisor denetimi (0 bulgu) — *AGENT 2*
- [x] Canlı User A ≠ User B ve `anon` RLS izolasyon testleri (`supabase/tests/rls_profiles.sql`) — *AGENT 6*
- [x] `@supabase/ssr` client/server ayrımı, Next.js 16 `src/proxy.ts` (`getClaims()`), `/auth/confirm` ve `/auth/signout` route handler'ları — *AGENT 4*
- [x] Türkçe Auth ekranları (`/giris`, `/kayit`, `/sifre-sifirla`, `/sifre-guncelle`) ve korumalı `/dashboard` profil/gizlilik tercihleri ekranı — *AGENT 4*
- [x] FastAPI JWKS tabanlı Supabase JWT doğrulaması (`app/security/auth.py`, `GET /api/v1/auth/me`) ve Pytest kriptografik testleri (7/7) — *AGENT 2 & AGENT 6*
- [x] FAZ 2 onaylandı

## FAZ 3 — Finans Veri Modeli ve Manuel İşlemler *(Tamamlandı — Onay Bekleniyor)*

- [x] `categories`, `transactions`, `budgets`, `savings_goals` tabloları (`BIGINT` minor unit, check constraint'ler, FK indeksleri, 17 standart TR kategori) canlı Supabase'e uygulandı (`20261226000002_create_finance_core_tables.sql`) — *AGENT 2*
- [x] `FORCE RLS`, çapraz kategori sahiplik koruması, canlı User A ≠ User B & constraint testleri (`supabase/tests/rls_finance_core.sql`) ve security advisor (0 bulgu) — *AGENT 2 & AGENT 6*
- [x] Sentetik Türkçe demo seed script (`supabase/seed.sql`) — *AGENT 2*
- [x] Float'sız Türkçe para ayrıştırıcı (`packages/shared-contracts/src/money.ts`) ve Pydantic v2 finans şemaları (`app/schemas/finance.py`) — *AGENT 2 & AGENT 4*
- [x] Manuel gelir/gider CRUD + filtreleme (`/dashboard/islemler`), bütçe & tasarruf hedefleri (`/dashboard/butce`) ve panel özet sayaçları — *AGENT 4*
- [x] FAZ 3 onaylandı

## FAZ 4 — Deterministik Finance Engine *(Tamamlandı — Onay Bekleniyor)*

- [x] Pydantic v2 `FinanceMetrics` modelleri (`services/ai-backend/app/finance/models.py`) ve `packages/shared-contracts/src/index.ts` TS karşılıkları — *AGENT 2*
- [x] LLM'den tamamen bağımsız `Decimal` / `amount_minor` hesaplama motoru (`services/ai-backend/app/finance/engine.py`): gelir, gider, borç, tasarruf, net akış, kategori oranları, bütçe sapması, borç yükü risk bantları, hedef aylık birikimi ve dönem karşılaştırması — *AGENT 2*
- [x] Kapsamlı unit & float-yasağı testleri (`services/ai-backend/tests/test_finance_engine.py`, Bölüm 1.2 senaryosu dahil) — *AGENT 6*
- [x] FAZ 4 onaylandı

## FAZ 5 — LLM Provider Adapter *(Tamamlandı — Onaylandı)*

- [x] `google-genai 3.12.0` ve `openai 3.76.1` SDK'ları `uv` ile sabitlendi — *AGENT 5*
- [x] `LLMProvider` protokolü, normalize edilmiş hata hiyerarşisi (sır maskeli), `Decimal` maliyet hesaplayıcısı (`app/llm/{base,types,errors,pricing}.py`) — *AGENT 3*
- [x] `GeminiLLMProvider` (Interactions API v1, `store=False`), `OpenAILLMProvider` (Responses API, `store=False`) ve `FallbackLLMProvider` / factory — *AGENT 3*
- [x] Timeout, `Retry-After` destekli bounded backoff, 1 kez JSON schema repair ve mock Pytest paketi (`tests/test_llm_adapter.py`) — *AGENT 6*
- [x] FAZ 5 onaylandı

## FAZ 6 — İlk Ajan: Extraction Agent + Prompt Manager *(Tamamlandı — Onaylandı)*

- [x] Versiyonlu Prompt Manager (`app/prompts/{base,extraction,__init__}.py`): ortak güvenlik prompt'u, PII maskeleme (e-posta, IBAN, kart, GSM, TCKN), TR/EN prompt injection heuristiği ve `<UNTRUSTED_USER_DATA>` etiket izolasyonu — *AGENT 3*
- [x] Ajan meta şeması (`app/agents/base.py`: `AgentSpec`, SHA-256 `input_hash` içeren `AgentRunTelemetry`) — *AGENT 3*
- [x] `ExtractionAgent` (`app/agents/extraction.py`): Pydantic v2 şemaları (sıfır `float`), boş girdi kısa devresi, `LLMProvider` izolasyonu ve deterministik guardrails (missing fields, duplicate, approximate, low confidence `< 0.75`, tekilleştirilmiş Türkçe netleştirme soruları) — *AGENT 3*
- [x] 12 senaryolu sentetik Türkçe evaluation dataset (`tests/datasets/extraction_eval_cases.json`) ve 16 yeni Pytest testi (`tests/test_extraction_agent.py`) — *AGENT 6*
- [x] FAZ 6 onaylandı

## FAZ 7 — Categorization Agent *(Tamamlandı — Onaylandı)*

- [x] Standart 17 Türkçe kategori sözlüğü (`app/finance/categories.py`) ve `app/prompts/extraction.py` slug hizalaması — *AGENT 2 & AGENT 3*
- [x] `CATEGORIZATION_CONFIDENCE_THRESHOLD` (`Decimal`, varsayılan `0.75`) yapılandırması (`app/core/config.py`, `.env.example`) — *AGENT 5*
- [x] Kalıcı kullanıcı düzeltmesi tablosu `public.category_overrides` (`20261226000003_create_category_overrides.sql`, `FORCE RLS`), canlı RLS izolasyon testi (`rls_category_overrides.sql`) ve Security Advisor (0 bulgu) — *AGENT 2 & AGENT 6*
- [x] Repository arayüzü ve `InMemoryCategoryOverrideStore` (`app/repositories/category_overrides.py`) — *AGENT 2*
- [x] `CategorizationAgent` ve versiyonlu prompt (`app/prompts/categorization.py`, `app/agents/categorization.py`): kullanıcı düzeltmesi kısa devresi, PII maskeleme, orijinal açıklama koruma ve deterministik `other`/review guardrails — *AGENT 3*
- [x] 10 senaryolu Türkçe evaluation dataset (`tests/datasets/categorization_eval_cases.json`) ve 14 yeni Pytest testi (`tests/test_categorization_agent.py`) — *AGENT 6*
- [x] FAZ 7 onaylandı

## FAZ 8 — LangGraph Orchestrator *(Tamamlandı — Onay Bekleniyor)*

- [x] `langgraph==1.3.6` (`langchain-core==1.9.6`, `langgraph-checkpoint==4.4.2`) `uv` ile kuruldu ve kilitlendi — *AGENT 5*
- [x] `analysis_jobs`, `analysis_results`, `agent_runs` tabloları (`20261226000004_create_analysis_workflow_tables.sql`, `FORCE RLS`, partial unique idempotency), canlı RLS testi (`rls_analysis_workflow.sql`) ve Security Advisor (0 bulgu) — *AGENT 2 & AGENT 6*
- [x] `AnalysisJobStore` & `InMemoryAnalysisJobStore` (`app/repositories/analysis_jobs.py`) — *AGENT 2*
- [x] `AnalysisState` (sıfır `float`), 11 bağımsız test edilebilir node (`app/workflows/nodes.py`), `StateGraph` + `MemorySaver` checkpointer + pause/resume + idempotency + sınırlı Critic revizyonu (`app/workflows/orchestrator.py`) — *AGENT 3*
- [x] 7 kapsamlı orkestratör testi (`tests/test_langgraph_orchestrator.py`: happy path, tekil node, pause/resume checkpoint, idempotency/IDOR, retry & durum koruma, max 1 revizyon, iptal) — *AGENT 6*
- [x] FAZ 8 onaylandı (kullanıcı `/goal` ile FAZ 9–17 uçtan uca tamamlama talimatı verdi)

## FAZ 9 → FAZ 17 — Tam Ürün Teslimi *(Tamamlandı)*

- [x] **FAZ 9:** Analysis, Risk & Anomaly, Savings Coach, Critic ajanları + versiyonlu prompt'lar + 5 kalan Supabase tablosu (`recommendations`, `imports`, `reports`, `user_consents`, `audit_events`, `FORCE RLS`, canlı test yeşil)
- [x] **FAZ 10:** FastAPI `/api/v1/*` tüm endpoint'ler, kayan pencere rate limit (`429`), `Retry-After`, güvenlik başlıkları ve entegrasyon testleri
- [x] **FAZ 11:** Next.js 16.5 tam arayüz (Landing, Recharts Dashboard, AI Asistan, CSV İçe Aktar, Raporlar, Ayarlar) ve sunucu-içi BFF `/api/ai/*`
- [x] **FAZ 12:** İki aşamalı CSV içe aktarma (4 MB / 2.000 satır, formül enjeksiyon koruması, duplicate tespiti, onaylı kayıt)
- [x] **FAZ 13:** Deterministik HTML & Türkçe PDF rapor motoru (`fpdf2 2.9.0`), XSS kaçışı ve HMAC imzalı indirme
- [x] **FAZ 14:** `docs/SECURITY.md`, CSP, KVKK export/delete, statik secret & `edge` taraması
- [x] **FAZ 15:** 52 sentetik Türkçe eval seti, eş zamanlı 10 analiz testi, Vitest ve Playwright E2E spec
- [x] **FAZ 16:** Vercel Fluid Compute yapılandırmaları (`apps/web/vercel.json`, `services/ai-backend/{api/index.py,vercel.json}`), `docs/DEPLOYMENT.md`
- [x] **FAZ 17:** `README.md`, `docs/API.md`, `docs/PROMPTS_AND_AGENTS.md`, `.github/workflows/ci.yml`, `DECISIONS.md` (ADR-019–023)

---

## FAZ 1 → FAZ 17 Yol Haritası ve Sahiplik Tablosu

| Faz | Kapsam | Ana Sorumlu | Destek | Bağımlılık | Paralel? | Temel Kabul Kriteri |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **FAZ 1** | Monorepo (`pnpm` + `uv`), Next.js 16.5, FastAPI 0.168, lint/type-check, `/api/v1/health`, `.gitignore` | AGENT 5 & AGENT 2 | AGENT 4, AGENT 6 | FAZ 0 Onayı | Kısmen (`web` ∥ `ai-backend`) | `pnpm dev` ve FastAPI çalışıyor, health `200`, lint/type-check temiz |
| **FAZ 2** | Supabase kurulumu, `@supabase/ssr` Auth ekranları, `profiles` migration, RLS ve izolasyon testleri | AGENT 2 & AGENT 4 | AGENT 5, AGENT 6 | FAZ 1 | Evet (UI ∥ DB) | Kayıt/giriş/reset çalışıyor, dashboard korumalı, User A ≠ User B RLS testi yeşil |
| **FAZ 3** | Finans veri modeli (`categories`, `transactions`, `budgets`, `savings_goals`), `amount_minor` `BIGINT`, manuel CRUD UI, seed | AGENT 2 & AGENT 4 | AGENT 6 | FAZ 2 | Evet (API ∥ UI) | Gelir/gider CRUD çalışıyor, Türkçe tutar doğrulaması, kullanıcı izolasyonu |
| **FAZ 4** | Deterministik Finance Engine (toplam, oran, net akış, bütçe sapması, tasarruf oranı, borç yükü, hedef) | AGENT 2 | AGENT 6 | FAZ 3 | Hayır | %100 LLM'den bağımsız, `Decimal`/kuruş hatasız, sıfıra bölme & boş dönem testleri yeşil |
| **FAZ 5** | `LLMProvider` adaptörü (OpenAI / Gemini `store=False` / Anthropic), structured output, retry/timeout, token/maliyet sayacı | AGENT 3 | AGENT 1, AGENT 5, AGENT 6 | FAZ 1 | Hayır | SDK ajanlardan izole, config ile model değişimi, bozuk JSON & timeout testleri yeşil |
| **FAZ 6** | Extraction Agent (Pydantic şema, prompt, belirsizlik/yaklaşık tutar tespiti, clarification üretimi) | AGENT 3 | AGENT 6 | FAZ 4, FAZ 5 | Hayır | Yazılmayan tutar uydurulmuyor, Türkçe sayı/para birimi testi geçiyor |
| **FAZ 7** | Categorization Agent (15 kategori sözlüğü, confidence eşiği, kullanıcı düzeltmesi kalıcılığı) | AGENT 3 | AGENT 2, AGENT 6 | FAZ 6 | Hayır | Düşük güven skorları `other`/review'a gidiyor, Türkçe işlem testleri yeşil |
| **FAZ 8** | LangGraph Orchestrator (`AnalysisState`, conditional clarification edge, checkpoint, idempotency, trace) | AGENT 3 | AGENT 2, AGENT 6 | FAZ 4, 6, 7 | Hayır | Deterministik akış, pause/resume çalışıyor, mükerrer iş oluşmuyor |
| **FAZ 9** | Financial Analysis, Risk & Anomaly, Savings Coach ve Critic ajanları + kabul/ret/erteleme akışı | AGENT 3 | AGENT 2, AGENT 6 | FAZ 8 | Hayır | Her risk kanıtlı, veri dışı trend/rakam yok, tavsiye sınırı denetleniyor |
| **FAZ 10** | FastAPI servis katmanı (JWT doğrulama, async `/analysis`, clarification, cancel, rate limit, OpenAPI, hata standardı) | AGENT 2 | AGENT 5, AGENT 6 | FAZ 8, FAZ 9 | Hayır | Yetkisiz istek reddediliyor, başka `job_id` erişilemiyor, entegrasyon testleri yeşil |
| **FAZ 11** | Next.js kullanıcı arayüzü (Landing, Dashboard, Recharts grafikleri, AI Asistan, analiz ilerleme/sonuç, bütçe, hedef, rapor, ayarlar) | AGENT 4 | AGENT 6 | FAZ 3, FAZ 10 | Kısmen (Landing ∥ API) | Mobil+masaüstü uyumlu, loading/empty/error durumları, AI etiketi & disclaimer |
| **FAZ 12** | CSV içe aktarma (boyut/satır sınırı, sütun eşleştirme, önizleme, onaylı kayıt, duplicate & CSV injection koruması) | AGENT 2 & AGENT 4 | AGENT 5, AGENT 6 | FAZ 3, FAZ 11 | Evet | Kullanıcı onayı olmadan yazmıyor, formül enjeksiyonu engelleniyor |
| **FAZ 13** | PDF raporlama (deterministik HTML/PDF şablonu, Türkçe karakterler, private Supabase Storage, kısa süreli signed URL) | AGENT 2 & AGENT 3 | AGENT 4, AGENT 6 | FAZ 9, FAZ 11 | Hayır | Rakamlar dashboard ile %100 tutarlı, başka kullanıcı indiremiyor, disclaimer var |
| **FAZ 14** | Güvenlik & Gizlilik (secret scan, key rotation, CORS/CSP, CSRF, prompt injection testleri, PII log maskeleme, export/silme, KVKK kontrol listesi) | AGENT 5 | AGENT 2, AGENT 6 | FAZ 10–13 | Hayır | Secret sızıntısı yok, RLS/IDOR/prompt injection testleri yeşil, hukuki inceleme listesi hazır |
| **FAZ 15** | Kapsamlı Test & Kalite Güvence (Pytest, 50+ sentetik TR agent eval, Vitest, Playwright E2E, performans) | AGENT 6 | AGENT 2, 3, 4 | FAZ 14 | Hayır | 15 kritik senaryo ve E2E ana akış yeşil |
| **FAZ 16** | Vercel & Production Dağıtımı (Node 26 + Python 3.13 Fluid Compute, Preview/Prod env, Workflows v5 doğrulama, Sentry, smoke test) | AGENT 5 | AGENT 0, AGENT 6 | FAZ 15 | Hayır | Prod web/auth/API/agent/uzun işler sorunsuz, secret'lar yalnızca sunucuda |
| **FAZ 17** | GitHub, dokümantasyon ve teslim (README, diyagramlar, ekran görüntüleri, API/prompt docs, CI pipeline, tag/release, sentetik demo) | AGENT 0 & AGENT 5 | AGENT 6 | FAZ 16 | Evet | Sıfırdan tekrarlanabilir kurulum, temiz CI, sıfır secret, sentetik demo verisi |

---

## İlk Önerilen Uygulama Sırası (FAZ 1 Başlangıcı İçin)

1. `git init` ve `.gitignore` + kök `package.json` / `pnpm-workspace.yaml` oluşturma.
2. `apps/web` (Next.js 16.5 + TypeScript strict + Tailwind v4) iskeleti ve `services/ai-backend` (FastAPI + `uv` + `pyproject.toml`) iskeleti — **AGENT 4 ve AGENT 2 paralel**.
3. Ruff, mypy, ESLint (Flat Config), Prettier ve Vitest/Pytest smoke testlerinin bağlanması — **AGENT 5 ve AGENT 6**.
4. `GET /api/v1/health` ve temel web-backend bağlantı smoke testi.
