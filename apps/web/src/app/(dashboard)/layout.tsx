import Link from "next/link";
import { redirect } from "next/navigation";
import { LogOut, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { isSupabaseConfigured } from "@/lib/supabase/env";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const NAV_LINKS = [
  { href: "/dashboard", label: "Genel Bakış" },
  { href: "/dashboard/asistan", label: "AI Asistan" },
  { href: "/dashboard/islemler", label: "İşlemler" },
  { href: "/dashboard/butce", label: "Bütçe & Hedefler" },
  { href: "/dashboard/ice-aktar", label: "CSV İçe Aktar" },
  { href: "/dashboard/raporlar", label: "Raporlar" },
  { href: "/dashboard/ayarlar", label: "Ayarlar" },
] as const;

export default async function DashboardLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>): Promise<React.ReactElement> {
  if (!isSupabaseConfigured()) {
    redirect("/giris?hata=config");
  }

  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  const claims = data?.claims;

  if (!claims?.sub) {
    redirect("/giris");
  }

  const email = typeof claims.email === "string" ? claims.email : "Kullanıcı";

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-3">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 font-bold tracking-tight text-primary"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            </span>
            <span>AI Finance Agent</span>
          </Link>

          <div className="flex items-center gap-3">
            <span className="hidden text-sm text-muted-foreground md:inline">{email}</span>
            <form action="/auth/signout" method="post">
              <Button type="submit" variant="outline" size="sm">
                <LogOut className="h-4 w-4" aria-hidden="true" />
                <span className="hidden sm:inline">Çıkış Yap</span>
              </Button>
            </form>
          </div>

          <nav
            aria-label="Ana Panel Menüsü"
            className="flex w-full items-center gap-1 overflow-x-auto pb-1 sm:gap-2"
          >
            {NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="shrink-0 rounded-md px-2.5 py-1.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
    </div>
  );
}
