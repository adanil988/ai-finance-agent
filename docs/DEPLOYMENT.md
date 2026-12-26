# DEPLOYMENT.md — Vercel & Supabase Production Dağıtım Rehberi

> **Tarih:** 26 Aralık 2026 · **Mimari:** Node.js 26 LTS (`apps/web`) + Python 3.13 Fluid Compute (`services/ai-backend`)

## 1. Önerilen Proje Kurulumu (İki Ayrı Vercel Projesi — En Kararlı Yol)
1. GitHub deposunu Vercel'e bağlayın.
2. **Proje 1 — Frontend (`apps/web`):**
   - Root Directory: `apps/web`
   - Framework Preset: Next.js
   - Region: `fra1` (Supabase `eu-central-1` bölgesine en yakın)
   - Ortam değişkenleri:
     - `NEXT_PUBLIC_APP_URL=https://<web-domain>`
     - `NEXT_PUBLIC_SUPABASE_URL=https://bbnmofcmogtgquwrkpip.supabase.co`
     - `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=<publishable_key>`
     - `BACKEND_BASE_URL=https://<api-domain>`
     - `API_INTERNAL_SECRET=<güçlü_rastgele_değer>`
   - **Kural:** `NEXT_PUBLIC_` ön ekiyle hiçbir LLM anahtarı veya Supabase secret key tanımlamayın.
3. **Proje 2 — Backend (`services/ai-backend`):**
   - Root Directory: `services/ai-backend`
   - Entrypoint: `api/index.py` (`from app.main import app`)
   - Region: `fra1`
   - Ortam değişkenleri: `APP_ENV=production`, `SUPABASE_URL`, `ALLOWED_ORIGINS=https://<web-domain>`, `API_INTERNAL_SECRET`, `DEFAULT_LLM_PROVIDER`, `GOOGLE_API_KEY` *(üretimde Paid Tier zorunlu!)*, `GEMINI_STORE_INTERACTIONS=false`, `SENTRY_DSN` (isteğe bağlı).

## 2. Supabase Ayarları
- **Authentication → URL Configuration:**
  - Site URL: `https://<web-domain>`
  - Redirect URLs: `https://<web-domain>/auth/confirm`, `http://localhost:3000/auth/confirm`
- **Email Templates → Confirm signup:**
  - Link: `{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=email`

## 3. Uzun Süren Analizler (Vercel Workflows v5 Notu)
- Mevcut MVP, Vercel Python Fluid Compute üzerinde varsayılan 300 sn timeout ile çalışır.
- Yüksek hacimli veya insan onaylı (`needs_input`) işlerin günlerce askıda kalması gerektiğinde **Vercel Workflows v5** (`"use workflow"` / `"use step"` + `createHook` / `resumeHook`) katmanına geçilmelidir.

## 4. Production Smoke Test
```bash
curl -fsS https://<api-domain>/api/v1/health
curl -fsS https://<web-domain>/api/health
curl -I https://<web-domain>/dashboard   # HTTP 307 -> /giris beklenir
```
