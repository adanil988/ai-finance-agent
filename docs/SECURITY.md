# SECURITY.md — Güvenlik, Gizlilik ve KVKK Kontrol Listesi

> **Sürüm:** 1.0 (FAZ 14) · **Tarih:** 26 Aralık 2026

## 1. Teknik Güvenlik Mimarisi
- **Sır Yönetimi:** Hiçbir LLM API anahtarı (`GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) veya `SUPABASE_SECRET_KEY` frontend koduna veya `NEXT_PUBLIC_*` değişkenlerine yazılmaz.
- **Kimlik Doğrulama & Yetkilendirme:** Next.js 16 `src/proxy.ts` ve Dashboard Server Layout'ta `supabase.auth.getClaims()` kullanılır. FastAPI backend her korumalı endpoint'te Supabase JWKS (`ES256`/`RS256`) doğrular; `request.body` içindeki `user_id` alanına asla güvenilmez.
- **Veritabanı İzolasyonu (RLS):** Tüm kullanıcı tablolarında (`profiles`, `categories`, `transactions`, `budgets`, `savings_goals`, `category_overrides`, `analysis_jobs`, `analysis_results`, `agent_runs`, `recommendations`, `imports`, `reports`, `user_consents`, `audit_events`) `ENABLE` + `FORCE ROW LEVEL SECURITY`, `(select auth.uid())` initPlan ve çapraz tablo sahiplik kontrolleri aktiftir.
- **Güvenlik Başlıkları:** `apps/web/next.config.ts` (CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`) ve `app/main.py` (`X-Request-ID`, `nosniff`, `DENY`, `Cache-Control: no-store`).
- **Rate Limit & Boyut Sınırları:** Analiz endpoint'i kullanıcı başına `15 istek / 60 sn` (HTTP 429 + `Retry-After`). Metin limiti `12.000` karakter, CSV limiti `4 MB / 2.000 satır`.
- **CSV & XSS Koruması:** Formül enjeksiyonu karakterleriyle (`=`, `+`, `-`, `@`, `\t`, `\r`) başlayan CSV hücreleri otomatik tırnaklanıp işaretlenir. HTML raporlarında tüm dinamik alanlar `html.escape` ile kaçırılır.
- **LLM & Prompt Injection Savunması:** PII maskeleme (`redact_pii_for_llm`: e-posta, Türk IBAN, 16 haneli kart, Türk GSM, TCKN), sınır etiket izolasyonu (`<UNTRUSTED_USER_DATA>`, `<UNTRUSTED_TRANSACTION_ITEMS>`), kapanış etiketi kaçışı, TR/EN prompt injection tespiti ve `store=False`.
- **Log Maskeleme:** API anahtarları ve Bearer token'lar `sanitize_error_message` ile maskelenir; ham kullanıcı finans metni loglara ve `agent_runs` telemetrisine yazılmaz (yalnızca SHA-256 `input_hash`).

## 2. API Key Rotation Prosedürü
1. Sağlayıcı panelinde (Google AI Studio / OpenAI / Anthropic / Supabase) yeni anahtar oluşturun.
2. Vercel Preview/Production environment variables üzerinde yeni anahtarı güncelleyin ve yeniden deploy edin.
3. `/api/v1/health` ve sentetik analiz smoke testini doğrulayın.
4. Eski anahtarı sağlayıcı panelinde iptal (revoke) edin.
5. Git geçmişi veya log sızıntısı şüphesi varsa tüm aktif oturumları ve `API_INTERNAL_SECRET` değerini de döndürün.

## 3. Veri Saklama, Dışa Aktarma ve Silme
- Kullanıcılar `/dashboard/ayarlar` → `GET /api/v1/privacy/export` ile tüm verilerini JSON olarak dışa aktarabilir.
- `DELETE /api/v1/privacy/account` işlemi kullanıcıya ait tüm iş, işlem, bütçe, hedef, içe aktarma ve PDF rapor kayıtlarını siler; eski rapor indirme bağlantıları anında `404` döner.

## 4. KVKK Hukuki İnceleme Kontrol Listesi *(Canlıya Çıkış Öncesi Zorunlu)*
- [ ] Veri sorumlusu / veri işleyen rollerinin hukuken netleştirilmesi.
- [ ] Aydınlatma metni ve açık rıza metinlerinin hukuk uzmanı tarafından onaylanması (`user_consents` tablosu hazır).
- [ ] Yurt dışına veri aktarımı (Vercel / Supabase EU / LLM API) için KVKK md. 9 uygunluğu ve **Google Gemini Paid Tier** (içeriklerin eğitimde kullanılmadığı plan) geçişinin tamamlanması.
- [ ] Veri saklama ve imha politikası süresinin yayınlanması.
- [ ] Finansal farkındalık uyarısının (`STANDARD_DISCLAIMER_TR`) yasal kapsamının doğrulanması.
