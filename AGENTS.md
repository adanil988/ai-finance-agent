# AGENTS.md — AI Finance Agent Ekip ve Çalışma Kuralları

> **Son Güncelleme:** 26 Aralık 2026  
> **Durum:** FAZ 0 — Analiz ve Hazırlık Tamamlandı (Kullanıcı Onayı Bekleniyor)  
> **Ana Şartname:** [AI_Finance_Agent_Antigravity_Proje_Plani.md](./AI_Finance_Agent_Antigravity_Proje_Plani.md) *(not: `PROJECT_PLAN.md` olarak kopyalanması/adlandırılması önerilmektedir)*

Bu doküman iki farklı ajan katmanını birbirinden net biçimde ayırır:

1. **Bölüm A — Geliştirme Ekibi (Antigravity Build-Time Subagents):** Uygulamayı geliştiren, test eden ve denetleyen uzman AI ajanlar.
2. **Bölüm B — Ürün İçi Çok Ajanlı Sistem (LangGraph Runtime Agents):** Son kullanıcıların doğal dil finans girdilerini işleyen çalışma zamanı ajanları.

---

## Bölüm A — Antigravity Geliştirme Ekibi

Tüm uzman geliştirme ajanları Antigravity üzerinde `define_subagent` ile bu oturumda gerçek olarak tanımlanmıştır. **AGENT 0 (Orchestrator)** ana Antigravity oturumudur.

| Kod | Rol | Antigravity Subagent Adı | Araç Yetkileri | Sahiplenilen Dizinler |
| :--- | :--- | :--- | :--- | :--- |
| **AGENT 0** | Chief Architect / Orchestrator | Ana Oturum *(Main Agent)* | Tüm araçlar | Kök dokümanlar, entegrasyon, son onay |
| **AGENT 1** | AI Research & Model Specialist | `ai-research-model-specialist` | Read + MCP *(yazma yok)* | `API_STRATEGY.md` & `MODEL_MATRIX.md` önerileri *(AGENT 0 uygular)* |
| **AGENT 2** | Backend & Database Specialist | `backend-database-specialist` | Read + Write + MCP | `services/ai-backend/app/{api,finance,schemas,repositories,security}/`, `services/ai-backend/app/main.py`, `supabase/migrations/`, `supabase/seed.sql` |
| **AGENT 3** | Multi-Agent AI Engineer | `multi-agent-ai-engineer` | Read + Write + MCP | `services/ai-backend/app/{agents,workflows,prompts,llm}/` |
| **AGENT 4** | Frontend & UI/UX Specialist | `frontend-ui-ux-specialist` | Read + Write | `apps/web/` |
| **AGENT 5** | DevOps & Security Engineer | `devops-security-engineer` | Read + Write + MCP | `.github/`, `vercel.json` / `vercel.ts`, `.env.example`, `.gitignore`, `docs/SECURITY.md` |
| **AGENT 6** | QA & Test Engineer | `qa-test-engineer` | Read + Write | `services/ai-backend/tests/`, `apps/web/tests/`, `supabase/tests/` |

> **Önemli Not:** FAZ 0 keşif, resmî dokümantasyon doğrulama ve temel doküman oluşturma süreci doğrudan AGENT 0 tarafından yürütülmüştür. Alt ajanlar (`invoke_subagent`) FAZ 1 ve sonrasında paralel/sıralı iş paketleri için devreye alınacaktır.

### Görev Sınırları ve Çakışma Önleme Kuralları

1. **Tek Dosya Sahibi:** Her dizin ve dosya tek bir uzman ajanın sorumluluğundadır. Başka bir ajanın alanındaki dosya Orchestrator onayı olmadan değiştirilemez.
2. **Eş Zamanlı Düzenleme Yasağı:** İki ajan aynı anda aynı dosyaya yazamaz. Ortak sözleşmeler (`packages/shared-contracts/` ve `services/ai-backend/app/schemas/`) önce sabitlenir, sonra tüketici ajanlara devredilir.
3. **Sözleşme Önceliği:** API request/response şemaları, veritabanı sütun adları (`amount_minor` `BIGINT`) ve `AnalysisState` modeli değiştirilmeden önce `DECISIONS.md` güncellenir ve AGENT 0 onayı alınır.
4. **Raporlama Zorunluluğu:** Her alt ajan görevini bitirdiğinde değiştirdiği dosyaları, çalıştırdığı test/lint komutlarını, çıktıları, açık riskleri ve önerilen sonraki adımları AGENT 0'a raporlar.
5. **Faz Kapısı (Phase Gate):** Her faz sonunda testler ve kontroller çalıştırılır, sonuçlar `STATUS.md` dosyasına işlenir ve **kullanıcı onayı alınmadan bir sonraki faza geçilmez**.

---

## Bölüm B — Ürün İçi Çalışma Zamanı (Runtime) Çok Ajanlı Mimari

LangGraph üzerinde çalışan ve son kullanıcının finans verisini işleyen üretim hattı:

| Runtime Ajanı | Tür | Görev | Girdi / Çıktı İlkesi |
| :--- | :--- | :--- | :--- |
| **Orchestrator / Agent Controller** | LangGraph StateGraph | Akış sırası, retry, clarification pause/resume, checkpoint ve izleme | `AnalysisState` üzerinden tip güvenli orkestrasyon |
| **Agent 1 — Intake & Extraction** | LLM *(Structured Output)* | Serbest Türkçe metinden gelir, gider, borç ve hedef kalemlerini ayıklama | Tutar uydurmaz; belirsizleri `is_approximate` / `clarification_required` işaretler |
| **Agent 2 — Categorization** | LLM *(Structured Output)* | İşlemleri 15 standart kategoriye ayırma + confidence skoru | Düşük güven skorunda `other` ve kullanıcı onayı |
| **Finance Engine** | **LLM Değil (Deterministik Python)** | Toplam, oran, net nakit akışı, bütçe sapması, tasarruf oranı, borç yükü, hedef hesabı | `BIGINT amount_minor` + Python `Decimal`; sıfır binary `float` |
| **Agent 3 — Financial Analysis** | LLM *(Structured Output)* | Finance Engine metriklerini yorumlama ve içgörü üretme | Matematik yapmaz; önceki dönem yoksa trend uydurmaz |
| **Agent 4 — Risk & Anomaly** | Hibrit *(Kural + LLM)* | Kanıtlı risk tespiti (`info`, `low`, `medium`, `high`) ve mükerrer/anomali kontrolü | Her risk `metric_id` veya işlem kanıtıyla desteklenir |
| **Agent 5 — Savings Coach** | LLM *(Structured Output)* | Öncelikli, ölçülebilir ve yargılayıcı olmayan tasarruf önerileri | Zorunlu giderleri kesilmez etiketler; yatırım/kredi tavsiyesi vermez |
| **Agent 6 — Critic / QA** | Hibrit *(Kural + LLM)* | Tutarlılık, halüsinasyon, para birimi, şema ve tavsiye sınırı denetimi | `approved`, `needs_revision` (sınırlı retry) veya `needs_user_clarification` |
| **Agent 7 — Report Builder** | Şablon + LLM Özet | PDF/HTML rapor oluşturma ve kısa yönetici özeti | Tablolar ve grafikler %100 doğrulanmış veritabanı/engine verisinden üretilir |

---

## Bölüm C — Değiştirilemez 10 Mühendislik ve Güvenlik Kuralı

1. **Streamlit kullanılmaz;** frontend yalnızca Next.js App Router + TypeScript strict mod ile geliştirilir.
2. **Hiçbir LLM API anahtarı veya secret** frontend koduna, tarayıcı bundle'ına veya `NEXT_PUBLIC_*` değişkenlerine yazılmaz.
3. **Kimlik doğrulama** yalnızca sunucu tarafında doğrulanmış Supabase JWT/oturum üzerinden yapılır; istemciden gelen `user_id` alanına güvenilmez.
4. **Row Level Security (RLS)** kullanıcıya ait tüm Supabase tablolarında ve ilişkili alt tablolarda zorunludur.
5. **Finansal matematik** (toplam, oran, yüzde, hedef hesabı) LLM'ye bırakılmaz; deterministik Python `Decimal` / `amount_minor` (`BIGINT`) ile hesaplanır.
6. **Binary `float` ile para hesabı yapılmaz.**
7. **Tüm LLM çıktıları** Pydantic v2 / JSON Schema ile doğrulanmadan veritabanına yazılmaz.
8. **Kullanıcı girdisi güvenilmeyen veri** kabul edilir; prompt injection talimatları asla sistem talimatı gibi işlenmez.
9. **Kişisel veriler ve API anahtarları** loglara, hata mesajlarına, stack trace'lere veya Sentry event'lerine açık metin olarak yazılmaz; LLM çağrılarında `store=False` / Paid Tier gizlilik ayarları uygulanır.
10. **Testlerden geçmeyen kod** tamamlanmış sayılmaz; kullanıcı onayı olmadan veri kaydetme, CSV içe aktarma veya sonraki faza geçiş yapılmaz.
