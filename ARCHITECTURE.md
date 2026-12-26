# ARCHITECTURE.md — AI Finance Agent Sistem Mimarisi

> **Sürüm:** 1.0 (FAZ 0 Tasarım Dokümanı)  
> **Tarih:** 26 Aralık 2026  
> **Durum:** Tasarım Onayı Bekleniyor *(Henüz kod üretilmedi)*

---

## 1. Yüksek Seviye Sistem Mimarisi

```mermaid
flowchart TD
    U["Kullanıcı (Tarayıcı / Mobil)"] --> WEB["Next.js 16.5 App Router\n(Node.js 26 LTS - Fluid Compute)"]
    WEB --> AUTH["Supabase Auth\n(@supabase/ssr Cookie Oturumu)"]
    WEB --> BFF["Backend API / BFF\n(JWT Doğrulama + Rate Limit)"]
    BFF --> JOB["Analysis Job / Workflow\n(Seçenek A: Async Job -> Seçenek B: Vercel Workflows v5)"]
    JOB --> ORCH["LangGraph Orchestrator\n(Python 3.13 + FastAPI on Fluid Compute)"]

    ORCH --> EX["Extraction Agent"]
    EX --> CAT["Categorization Agent"]
    CAT --> CALC["Deterministic Finance Engine\n(Decimal / amount_minor BIGINT)"]
    CALC --> ANAL["Financial Analysis Agent"]
    ANAL --> RISK["Risk & Anomaly Agent"]
    RISK --> SAVE["Savings Coach Agent"]
    SAVE --> CRIT["Critic / QA Agent"]
    CRIT --> REP["Report Builder\n(Deterministik Şablon + Özet)"]

    ORCH --> LLM["LLMProvider Adapter\n(Config-driven, store=False)"]
    LLM --> OAI["OpenAI Responses API"]
    LLM --> GEM["Google Gemini Interactions API"]
    LLM --> ANT["Anthropic Claude Messages API"]

    BFF --> DB[("Supabase PostgreSQL\n14 Tablo + Zorunlu RLS")]
    ORCH --> DB
    REP --> STORE["Supabase Storage\n(Private Bucket + Signed URL)"]
    WEB --> STORE
```

---

## 2. Monorepo Yapısı (`pnpm` + `uv`)

```text
ai-finance-agent/
├── apps/
│   └── web/                       # Next.js 16.5 App Router + TypeScript strict + Tailwind v4 + shadcn/ui
│       ├── app/
│       │   ├── (marketing)/       # Landing, Gizlilik, SSS
│       │   ├── (auth)/            # Kayıt, Giriş, Şifre Sıfırlama, Doğrulama
│       │   ├── (dashboard)/       # Dashboard, Asistan, Sonuç, İşlemler, Bütçe, Hedef, Rapor, Ayarlar
│       │   └── api/               # Route Handlers / BFF (Node.js 26 LTS, Edge YASAK)
│       ├── components/
│       ├── features/
│       ├── lib/
│       │   ├── supabase/          # server.ts & client.ts (@supabase/ssr)
│       │   ├── auth/
│       │   └── api-client/
│       └── package.json
├── services/
│   └── ai-backend/                # Python 3.13 + FastAPI + LangGraph (uv ile yönetilir)
│       ├── app/
│       │   ├── api/               # /api/v1/* endpoint'leri
│       │   ├── agents/            # Uzman LLM ajan tanımları
│       │   ├── workflows/         # LangGraph StateGraph & checkpointing
│       │   ├── prompts/           # Versiyonlanmış prompt şablonları
│       │   ├── llm/               # LLMProvider protokolü & provider adaptörleri
│       │   ├── finance/           # Deterministik Decimal / minor-unit hesaplama motoru
│       │   ├── schemas/           # Pydantic v2 sözleşmeleri
│       │   ├── repositories/      # Supabase veri erişim katmanı
│       │   ├── security/          # JWT doğrulama, PII maskeleme, rate limit
│       │   └── main.py
│       ├── tests/                 # Pytest unit, integration, security & 50+ TR eval veri seti
│       └── pyproject.toml
├── packages/
│   └── shared-contracts/          # OpenAPI şemaları / ortak JSON Schema / TS tipleri
├── supabase/
│   ├── migrations/                # Sürümlenmiş SQL migration dosyaları
│   ├── seed.sql                   # Sentetik demo verisi (kişisel veri içermez)
│   └── tests/                     # RLS çapraz kullanıcı izolasyon testleri
├── docs/
│   ├── SECURITY.md
│   └── ADR/
├── .github/workflows/             # CI/CD (lint, type-check, test, RLS, secret scan)
├── vercel.json / vercel.ts        # Vercel deployment yapılandırması
├── .env.example
├── AGENTS.md
├── ARCHITECTURE.md
├── DECISIONS.md
├── MODEL_MATRIX.md
├── API_STRATEGY.md
├── STATUS.md
├── TASKS.md
└── PROJECT_PLAN.md / AI_Finance_Agent_Antigravity_Proje_Plani.md
```

---

## 3. LangGraph Çalışma Zamanı Akışı (`AnalysisState`)

```mermaid
flowchart TD
    A["Kullanıcı Metni / CSV"] --> B["Input Validation & PII Maskeleme"]
    B --> C["Orchestrator (AnalysisState)"]
    C --> D["Extraction Agent"]
    D --> E{"Belirsiz / Eksik\nAlan Var mı?"}
    E -- "Evet" --> F["status = needs_input\n(Kullanıcı Yanıtı Bekle)"]
    F --> D
    E -- "Hayır" --> G["Categorization Agent"]
    G --> H["Deterministic Finance Engine\n(Decimal / BIGINT)"]
    H --> I["Financial Analysis Agent"]
    I --> J["Risk & Anomaly Agent"]
    J --> K["Savings Coach Agent"]
    K --> L["Critic / QA Agent"]
    L --> M{"Kalite Kontrol\nGeçti mi?"}
    M -- "needs_revision (max 1 retry)" --> N["İlgili Adımı Düzelt"]
    N --> L
    M -- "needs_user_clarification" --> F
    M -- "approved" --> O["Report Builder"]
    O --> P["DB Kayıt + Private PDF Storage"]
```

**Temel Durum İlkeleri:**
- `AnalysisState`, Pydantic v2 tabanlıdır (`default_factory`, enum, katı doğrulayıcılar).
- Tüm tutarlar `amount_minor: int` (kuruş/minor unit) ve `currency: str` (`ISO 4217`, varsayılan `TRY`) taşınır.
- Her adım `agent_runs` tablosuna `agent_name`, `model_provider`, `model_id`, `status`, `input_hash`, `latency_ms`, `token_usage` ve `estimated_cost` olarak kaydedilir; ham finansal metin loglarda çoğaltılmaz.
- İdempotency anahtarı ile aynı `job_id` iki kez tetiklendiğinde mükerrer kayıt oluşmaz.

---

## 4. Vercel Dağıtım ve Çalışma Zamanı Mimarisi

26 Aralık 2026 itibarıyla doğrulanmış Vercel platform yetenekleri:

| Bileşen | Çalışma Zamanı | Limit / Konfigürasyon | Mimari Not |
| :--- | :--- | :--- | :--- |
| **Next.js 16.5 (`apps/web`)** | **Node.js 26 LTS** (Fluid Compute) | Varsayılan **300 sn** (Hobby/Pro), 800 sn GA / 1800 sn Beta (Pro/Ent) | **`export const runtime = 'edge'` yasaktır** (Next.js 16.3+ ile kaldırıldı). SSE/streaming Node.js üzerinde sıfır config ile çalışır. |
| **FastAPI (`services/ai-backend`)** | **Python 3.13** (Fluid Compute) | **500 MB** standart paket (Large Functions Beta ile **5 GB**, `VERCEL_SUPPORT_LARGE_FUNCTIONS=1`) | Fluid Compute instance'ları eş zamanlı isteklerde yeniden kullanır; cold start düşüktür. |
| **Payload Sınırı** | HTTP Request/Response | **4.5 MB** | CSV yükleme ve PDF rapor indirmeleri fonksiyon üzerinden değil, **Supabase Storage kısa süreli signed URL** ile yapılır. |
| **Konfigürasyon** | `vercel.ts` (`@vercel/config`) veya `vercel.json` | Region: Supabase bölgesine en yakın (ör. `fra1` — AB) | Tek deployment içinde `services` (Vercel Services Beta) veya ayrı projeler kullanılabilir. |

### Aşamalı Dağıtım Stratejisi

- **Seçenek A — MVP (FAZ 1–10):** Next.js ve FastAPI aynı monorepo içinde **Vercel Services (Beta)** *(veya Beta riskinden kaçınmak istenirse iki ayrı Vercel projesi)* üzerinde yayınlanır. `BACKEND_INTERNAL_URL` service binding üzerinden özel iletişim kurulur; ancak binding ağ erişimi sağlar, kimlik doğrulama yerine geçmez — FastAPI yine de JWT + `API_INTERNAL_SECRET` doğrular.
- **Seçenek B — Dayanıklı Üretim (FAZ 11–16):** Uzun süren çok ajanlı analizler ve kullanıcı onayı (`needs_input`) beklemeleri için **Vercel Workflows v5 (`workflow@latest`, Nisan 2026'dan beri GA)** kullanılır. TypeScript tarafındaki `"use workflow"` orkestratörü, `"use step"` adımlarıyla Python FastAPI ajan endpoint'lerini çağırır; `createHook` / `resumeHook` ile kullanıcı yanıtını bekleme süreci crash-safe ve sıfır worker maliyetiyle yürütülür.

---

## 5. Supabase Veritabanı, Auth ve Storage Mimarisi

### 5.1 Ana Tablolar (14 Tablo)

| Grup | Tablolar |
| :--- | :--- |
| **Kullanıcı & Yetki** | `profiles`, `user_consents`, `audit_events` |
| **Finans Çekirdeği** | `financial_accounts`, `categories`, `transactions`, `budgets`, `savings_goals` |
| **AI İş Akışı & Çıktı** | `analysis_jobs`, `analysis_results`, `agent_runs`, `recommendations` |
| **Dosya & Rapor** | `imports`, `reports` |

### 5.2 Para ve Veri Doğrulama Standardı
- `transactions.amount_minor` alanı `BIGINT` (TRY için kuruş; örn. `1.250,50 TL` → `125050`).
- `currency` alanı `CHAR(3)` ISO 4217 kodu.
- Tüm tarihler `TIMESTAMPTZ` (UTC saklanır, kullanıcı saat dilimiyle gösterilir).
- Tüm SQL şema değişiklikleri `supabase/migrations/` altında sürümlenir.

### 5.3 Kimlik Doğrulama ve Anahtar Modeli
- Güncel Supabase anahtar ayrımı:
  - Tarayıcı uyumlu: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`
  - Yalnızca sunucu: `SUPABASE_SECRET_KEY` *(eski `anon` / `service_role` isimlendirmesiyle karıştırılmaz; yönetim görevi dışında RLS bypass için kullanılmaz)*
- Next.js tarafında `@supabase/ssr` `0.12.7` ve `@supabase/supabase-js` `2.121.0` ile ayrı `server.ts` ve `client.ts` istemcileri.
- FastAPI her korumalı istekte Supabase JWT doğrulaması yapar; `auth.uid()` eşleşmeyen hiçbir sorgu veya işleme izin vermez.

### 5.4 Row Level Security (RLS) ve Storage
- Kullanıcıya ait **14 tablonun tamamında** `ALTER TABLE ... ENABLE ROW LEVEL SECURITY;` uygulanır.
- Temel kural: `SELECT`, `INSERT`, `UPDATE`, `DELETE` politikalarında `authenticated` rolü için `auth.uid() = user_id`.
- İlişkili alt tablolar (`agent_runs`, `analysis_results`, `recommendations`) üst tablodaki (`analysis_jobs`) sahiplik kontrolüne bağlanır.
- Supabase Storage `reports` ve `imports` bucket'ları **private** olur; erişim yalnızca sahiplik doğrulandıktan sonra üretilen kısa süreli **signed URL** ile verilir.

---

## 6. Güvenlik, Gizlilik ve KVKK Sınırları

1. **Veri Minimizasyonu:** İsim, e-posta, TCKN, kart numarası, IBAN gibi kimlik bilgileri LLM bağlamına gönderilmez.
2. **Sağlayıcı Gizliliği:** Google Gemini API yalnızca **Paid Tier** ve `store=False` ile kullanılır; OpenAI ve Anthropic API'lerinde de veri saklama/eğitim dışı kurumsal ayarlar doğrulanır.
3. **CSV & PDF Güvenliği:** Formül enjeksiyonu (`=`, `+`, `-`, `@`) temizlenir; PDF şablonlarında kullanıcı metni HTML-escape edilir.
4. **Prompt Injection Savunması:** Kullanıcı girdisi yapılandırılmış veri bloku içinde izole edilir; araç/kod çalıştırma yetkisi LLM'ye verilmez.
5. **Yasal Sorumluluk Sınırı:** Platform finansal farkındalık ve bütçe takip aracıdır; lisanslı yatırım, kredi veya vergi danışmanlığı vermez.
6. **KVKK Notu:** Türkiye'de canlıya alınmadan önce yurt dışına veri aktarımı (LLM sağlayıcıları, Supabase, Vercel bölgeleri), aydınlatma metni, açık rıza ve saklama/imha süreleri **uzman hukuk danışmanı** tarafından değerlendirilmelidir.
