# API.md — AI Finance Agent API Sözleşmesi (`/api/v1`)

Tüm korumalı endpoint'ler `Authorization: Bearer <Supabase_JWT>` başlığı gerektirir ve standart hata zarfı döndürür:

```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Türkçe kullanıcı dostu mesaj.",
    "request_id": "uuid",
    "details": []
  }
}
```

| Method | Endpoint | Yetki | Açıklama |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Açık | Servis sağlık kontrolü |
| `GET` | `/api/v1/auth/me` | JWT | Doğrulanmış kullanıcı kimliği |
| `POST` | `/api/v1/analysis` | JWT + Rate Limit | Yeni çok ajanlı analiz başlat (`idempotency_key`, `run_async`) |
| `GET` | `/api/v1/analysis` | JWT | Kullanıcının kendi analiz işleri |
| `GET` | `/api/v1/analysis/{job_id}` | JWT + Sahiplik | Analiz durumu ve sonucu (başka kullanıcı → `404`) |
| `POST` | `/api/v1/analysis/{job_id}/clarifications` | JWT + Sahiplik | Duraklatılmış `needs_input` işini yanıtlarla devam ettir |
| `POST` | `/api/v1/analysis/{job_id}/cancel` | JWT + Sahiplik | `queued` / `needs_input` işini iptal et |
| `PATCH` | `/api/v1/analysis/{job_id}/recommendations/{id}` | JWT + Sahiplik | Tasarruf önerisi kararı (`accepted` / `rejected` / `deferred`) |
| `GET/POST` | `/api/v1/transactions` | JWT | Manuel işlem listeleme ve oluşturma (`amount_minor` `BIGINT`) |
| `PATCH/DELETE` | `/api/v1/transactions/{id}` | JWT + Sahiplik | İşlem güncelleme / silme |
| `GET/POST` | `/api/v1/budgets` | JWT | Bütçe listeleme ve oluşturma |
| `GET/POST` | `/api/v1/goals` | JWT | Tasarruf hedefleri |
| `GET` | `/api/v1/dashboard/summary` | JWT | Deterministik Finance Engine özeti |
| `POST` | `/api/v1/imports/preview` | JWT | İki aşamalı CSV doğrulama ve önizleme (yazmaz) |
| `POST` | `/api/v1/imports/commit` | JWT | Açık onay (`confirmed: true`) ile CSV kaydı |
| `GET` | `/api/v1/imports` | JWT | CSV içe aktarma geçmişi |
| `GET/POST` | `/api/v1/reports` | JWT | Rapor listesi ve deterministik PDF üretimi |
| `GET` | `/api/v1/reports/{id}/download` | JWT + Token | Kısa süreli imzalı PDF indirme |
| `GET` | `/api/v1/privacy/export` | JWT | KVKK JSON veri dışa aktarımı |
| `DELETE` | `/api/v1/privacy/account` | JWT | Kullanıcıya ait tüm arka uç verilerini ve raporlarını silme |

> Next.js BFF katmanı (`/api/ai/*`) aynı sözleşmeyi tarayıcıya güvenli sunucu-içi JWT ile taşır.
