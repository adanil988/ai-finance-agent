import Link from "next/link";
import {
  BarChart3,
  CheckCircle2,
  FileText,
  Lock,
  ShieldCheck,
  Sparkles,
  Upload,
} from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const STEPS = [
  {
    step: "1",
    title: "Gelir ve giderini yaz veya CSV yükle",
    desc: "Serbest Türkçe metin gir ya da manuel işlem ekle. Yazmadığın hiçbir tutar tahmin edilmez.",
  },
  {
    step: "2",
    title: "Yapay zekâ ayıklar ve sınıflandırır",
    desc: "PII bilgileri maskelenir; Extraction ve Categorization ajanları kayıtları 17 kategoriye ayırır.",
  },
  {
    step: "3",
    title: "Deterministik Finance Engine hesaplar",
    desc: "Tüm toplamlar, bütçe sapmaları ve oranlar LLM dışında kuruş hassasiyetiyle (BIGINT/Decimal) hesaplanır.",
  },
  {
    step: "4",
    title: "İçgörü, risk ve PDF raporunu al",
    desc: "Kanıtlı riskleri ve yargısız tasarruf önerilerini incele; tek tıkla imzalı PDF raporu oluştur.",
  },
] as const;

const FEATURES = [
  {
    icon: Sparkles,
    title: "Çok Ajanlı Mimari",
    desc: "LangGraph orkestrasyonunda Extraction, Categorization, Analysis, Risk, Savings Coach ve Critic ajanları birlikte çalışır.",
  },
  {
    icon: BarChart3,
    title: "Sıfır Halüsinasyonlu Hesaplama",
    desc: "Gelir, gider, borç yükü ve tasarruf oranı asla dil modeline bırakılmaz; deterministik motor doğrular.",
  },
  {
    icon: Lock,
    title: "RLS ve Veri İzolasyonu",
    desc: "Supabase PostgreSQL FORCE RLS ve JWT doğrulaması ile her kullanıcı yalnızca kendi verisini görür.",
  },
  {
    icon: Upload,
    title: "Güvenli CSV İçe Aktarma",
    desc: "Önizleme, mükerrer tespiti ve Excel formül enjeksiyonu koruması olmadan veritabanına tek satır yazılmaz.",
  },
  {
    icon: FileText,
    title: "İmzalı PDF Raporlar",
    desc: "Türkçe karakter destekli deterministik raporlar yalnızca kısa süreli yetkili bağlantıyla indirilebilir.",
  },
  {
    icon: ShieldCheck,
    title: "KVKK & Gizlilik Öncelikli",
    desc: "IBAN, kart, e-posta ve telefon desenleri maskelenir; verini dışa aktarabilir veya hesabınla silebilirsin.",
  },
] as const;

const FAQS = [
  {
    q: "Banka şifremi veya kart bilgilerimi girmem gerekiyor mu?",
    a: "Hayır. MVP kapsamında banka bağlantısı, ödeme veya para transferi yoktur. Yalnızca kendi girdiğiniz özet veriler işlenir.",
  },
  {
    q: "Yapay zekâ hesaplamalarda hata yapar mı?",
    a: "Tüm aritmetik işlemler LLM dışında çalışan deterministik Finance Engine tarafından kuruş (integer minor unit) ve Decimal ile hesaplanır.",
  },
  {
    q: "Bu uygulama yatırım veya kredi tavsiyesi veriyor mu?",
    a: "Hayır. Üretilen tüm çıktılar finansal farkındalık ve bütçe planlama amaçlıdır; lisanslı profesyonel danışmanlık değildir.",
  },
] as const;

export default function LandingPage(): React.ReactElement {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b border-border bg-card/80 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Link href="/" className="inline-flex items-center gap-2 font-bold text-primary">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            </span>
            <span>AI Finance Agent</span>
          </Link>
          <div className="flex items-center gap-2">
            <Link href="/giris" className={buttonVariants({ variant: "ghost", size: "sm" })}>
              Giriş Yap
            </Link>
            <Link href="/kayit" className={buttonVariants({ size: "sm" })}>
              Ücretsiz Başla
            </Link>
          </div>
        </div>
      </header>

      <main>
        <section className="mx-auto max-w-6xl px-6 py-16 md:py-24">
          <div className="max-w-3xl space-y-6">
            <span className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-primary">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Çok Ajanlı Kişisel Finans Farkındalık Platformu
            </span>
            <h1 className="text-4xl font-bold tracking-tight text-primary sm:text-5xl">
              Harcamalarını Türkçe yaz, doğrulanmış finansal özetini saniyeler içinde gör.
            </h1>
            <p className="text-lg text-muted-foreground">
              Gelir, gider, borç ve tasarruf hedeflerini tek panelde yönet. Deterministik hesaplama
              motoru ve güvenlik denetimli yapay zekâ ajanlarıyla bütçene netlik kazandır.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link href="/kayit" className={buttonVariants({ size: "lg" })}>
                Hesap Oluştur
              </Link>
              <Link href="/giris" className={buttonVariants({ variant: "outline", size: "lg" })}>
                Panele Giriş Yap
              </Link>
            </div>
            <p className="text-xs text-muted-foreground">
              Uyarı: Bu platform finansal farkındalık ve eğitim amaçlıdır; yatırım, kredi, vergi
              veya hukuki danışmanlık hizmeti sunmaz.
            </p>
          </div>
        </section>

        <section className="border-t border-border bg-card/50 py-16">
          <div className="mx-auto max-w-6xl px-6">
            <h2 className="mb-8 text-2xl font-bold tracking-tight text-primary">Nasıl Çalışır?</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((item) => (
                <Card key={item.step}>
                  <CardHeader>
                    <span className="mb-2 inline-flex h-7 w-7 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
                      {item.step}
                    </span>
                    <CardTitle className="text-base">{item.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <CardDescription>{item.desc}</CardDescription>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 py-16">
          <h2 className="mb-8 text-2xl font-bold tracking-tight text-primary">
            Öne Çıkan Özellikler
          </h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <Card key={feat.title}>
                  <CardHeader>
                    <Icon className="mb-2 h-5 w-5 text-accent" aria-hidden="true" />
                    <CardTitle className="text-base">{feat.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <CardDescription>{feat.desc}</CardDescription>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </section>

        <section className="border-t border-border bg-card/50 py-16">
          <div className="mx-auto max-w-6xl px-6">
            <h2 className="mb-6 text-2xl font-bold tracking-tight text-primary">
              Güvenlik ve Gizlilik
            </h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {[
                "API anahtarları ve LLM çağrıları yalnızca sunucu tarafında tutulur.",
                "Tüm kullanıcı tablolarında Supabase FORCE RLS zorunludur.",
                "LLM çağrılarında store=False varsayılandır; PII desenleri maskelenir.",
                "Verileriniz onayınız olmadan kaydedilmez; dilediğiniz an dışa aktarıp silebilirsiniz.",
              ].map((line) => (
                <div
                  key={line}
                  className="flex items-start gap-2 rounded-lg border border-border bg-card p-4 text-sm"
                >
                  <CheckCircle2
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                    aria-hidden="true"
                  />
                  <span>{line}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-4xl px-6 py-16">
          <h2 className="mb-6 text-2xl font-bold tracking-tight text-primary">
            Sıkça Sorulan Sorular
          </h2>
          <div className="space-y-4">
            {FAQS.map((faq) => (
              <Card key={faq.q}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-base">{faq.q}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground">{faq.a}</p>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-border bg-card py-8">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-6 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <span>© 2026 AI Finance Agent — Sentetik demo verisi ile geliştirilmiştir.</span>
          <span>
            Finansal farkındalık amaçlıdır; profesyonel yatırım, kredi veya vergi tavsiyesi
            değildir.
          </span>
        </div>
      </footer>
    </div>
  );
}
