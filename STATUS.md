# STATUS.md — Güncel Proje Durumu

> **Son Güncelleme:** 26 Aralık 2026  
> **Proje Durumu:** ✅ **FAZ 0 → FAZ 17 Tamamlandı (Üretim-Hazır MVP Teslimi)**

---

## Faz Özeti

| Faz | Kapsam | Durum |
| :--- | :--- | :--- |
| FAZ 0–8 | Analiz, Monorepo, Supabase Auth/RLS, Finance Core, Engine, LLM Adapter, Extraction, Categorization, LangGraph Orchestrator | ✅ Tamamlandı |
| FAZ 9 | Financial Analysis, Risk & Anomaly, Savings Coach, Critic ajanları + kalan 5 Supabase RLS tablosu | ✅ Tamamlandı |
| FAZ 10 | FastAPI `/api/v1/*` servis katmanı, JWKS JWT, IDOR koruması, rate limit (429), güvenlik başlıkları | ✅ Tamamlandı |
| FAZ 11 | Next.js 16.5 Landing, Recharts Dashboard, AI Asistan, İşlemler, Bütçe, CSV, Raporlar, Ayarlar + BFF `/api/ai/*` | ✅ Tamamlandı |
| FAZ 12 | İki aşamalı CSV içe aktarma (4 MB / 2.000 satır, TR para parser, formül enjeksiyon & duplicate koruması) | ✅ Tamamlandı |
| FAZ 13 | Deterministik HTML/PDF rapor üretici (`fpdf2 2.9.0`, XSS kaçışı, Türkçe TTF, HMAC imzalı indirme) | ✅ Tamamlandı |
| FAZ 14 | `docs/SECURITY.md`, KVKK export & hesap silme, CSP, statik secret & `edge` taraması | ✅ Tamamlandı |
| FAZ 15 | 52 sentetik Türkçe eval seti, eş zamanlı 10 analiz testi, Vitest + Playwright E2E spec | ✅ Tamamlandı |
| FAZ 16 | Vercel yapılandırmaları (`apps/web/vercel.json`, `services/ai-backend/{api/index.py,vercel.json}`), `docs/DEPLOYMENT.md` | ✅ Tamamlandı |
| FAZ 17 | `README.md`, `docs/API.md`, `docs/PROMPTS_AND_AGENTS.md`, `.github/workflows/ci.yml`, `DECISIONS.md` | ✅ Tamamlandı |

## Dış Kullanıcı Aksiyonları (Canlı Yayına Alma İçin)
1. Google AI Studio'dan `GOOGLE_API_KEY` (üretimde **Paid Tier** zorunludur).
2. GitHub remote repository oluşturup push yapmak ve Vercel'e (`apps/web` & `services/ai-backend`) bağlamak.
3. Supabase Authentication → Email Templates şablonunu `token_hash` formatına güncellemek ve canlı redirect URL'lerini eklemek.
4. Canlıya çıkmadan önce `docs/SECURITY.md` içindeki KVKK hukuk uzmanı kontrol listesini tamamlamak.
