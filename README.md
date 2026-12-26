# AI Finance Agent — Multi-Agent Kişisel Finans Platformu

Türkçe öncelikli, güvenli, deterministik hesaplama motorlu ve çok ajanlı kişisel finans analiz platformu.

> **Uyarı:** Bu uygulama finansal farkındalık ve bütçe planlama amaçlıdır. Yatırım, kredi, vergi veya hukuki danışmanlık hizmeti sunmaz. Banka bağlantısı, ödeme veya para transferi içermez.

## Mimari Genel Bakış

```mermaid
flowchart LR
    U["Kullanıcı"] --> W["Next.js 16.5 App Router\n(Node.js 26 LTS)"]
    W --> S["Supabase Auth & Postgres\n(14+ Tablo, FORCE RLS)"]
    W --> B["Next.js BFF (/api/ai/*)"]
    B --> F["FastAPI + LangGraph 1.3.6\n(Python 3.13)"]
    F --> A["7 Uzman Ajan\n(Extraction -> Critic)"]
    F --> E["Deterministik Finance Engine\n(BIGINT minor / Decimal)"]
    F --> R["PDF/HTML Rapor & CSV Importer"]
    A --> L["LLMProvider Adaptörü\n(Gemini / OpenAI, store=False)"]
```

## Öne Çıkan Özellikler
- **Çok Ajanlı İş Akışı (LangGraph 1.3.6):** Extraction → Categorization → Finance Engine → Financial Analysis → Risk & Anomaly → Savings Coach → Critic → Report.
- **Sıfır `float` Finansal Hesaplama:** Tüm para değerleri `BIGINT` minor unit (TRY için kuruş), tüm oranlar `Decimal` (`ROUND_HALF_UP`).
- **Sağlayıcıdan Bağımsız LLM Katmanı:** `LLMProvider` adaptörü (`google-genai 3.12.0`, `openai 3.76.1`), `store=False`, 1 kez JSON onarımı, bounded backoff, PII maskeleme ve prompt injection savunması.
- **Güvenlik & KVKK:** Tüm Supabase tablolarında `ENABLE` + `FORCE ROW LEVEL SECURITY`, FastAPI JWKS JWT doğrulama, CSP/X-Frame-Options/nosniff, rate limiting (HTTP 429), CSV formül enjeksiyon koruması, HMAC imzalı kısa süreli PDF indirme, JSON veri dışa aktarma ve hesap silme.
- **Türkçe Deneyim:** Landing, Auth, Genel Bakış (Recharts), AI Asistan, İşlemler, Bütçe & Hedefler, CSV İçe Aktar, Raporlar ve Ayarlar ekranları.

## Hızlı Kurulum

### Gereksinimler
- Node.js 22+ (önerilen 26 LTS) & `pnpm 12+`
- Python `3.13` & `uv 0.14+`
- Supabase projesi (veya canlı proje yapılandırması)

### 1. Ortam Değişkenleri
`.env.example` dosyasını referans alarak:
- `apps/web/.env.local` → `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `BACKEND_BASE_URL`
- `services/ai-backend/.env` → `SUPABASE_URL`, `DEFAULT_LLM_PROVIDER=gemini`, `GOOGLE_API_KEY` *(sentetik test için Free Tier; gerçek veri için Paid Tier zorunludur)*

### 2. Kurulum ve Çalıştırma
```bash
# Monorepo JS bağımlılıkları
pnpm install

# Backend bağımlılıkları
cd services/ai-backend
uv sync

# Backend başlatma (http://127.0.0.1:8000)
uv run uvicorn app.main:app --reload --port 8000

# Frontend başlatma (http://localhost:3000)
pnpm --filter @ai-finance/web dev
```

## Test ve Kalite Komutları

```bash
# Backend
cd services/ai-backend
uv run ruff check .
uv run ruff format --check .
uv run mypy app tests
uv run pytest -v

# Frontend
pnpm typecheck
pnpm lint
pnpm test:web
pnpm format:check
pnpm build
```

## Dokümantasyon
- [Mimari](ARCHITECTURE.md)
- [Mimari Karar Kayıtları (ADR)](DECISIONS.md)
- [API Sözleşmesi](docs/API.md)
- [Ajan ve Prompt Versiyonları](docs/PROMPTS_AND_AGENTS.md)
- [Güvenlik ve KVKK Kontrol Listesi](docs/SECURITY.md)
- [Vercel & Supabase Dağıtım Rehberi](docs/DEPLOYMENT.md)
- [Güncel Durum](STATUS.md) · [Görev Listesi](TASKS.md)
