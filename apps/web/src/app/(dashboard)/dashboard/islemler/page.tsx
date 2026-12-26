import { redirect } from "next/navigation";
import {
  formatMinorToDisplay,
  type Category,
  type Transaction,
} from "@ai-finance/shared-contracts";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  FINANCE_CURRENCIES,
  TRANSACTION_TYPES,
  TRANSACTION_TYPE_LABELS,
  isValidIsoDate,
} from "@/features/finance/schemas";
import { AddTransactionForm, TransactionsList } from "@/features/finance/transactions-client";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

interface TransactionsPageProps {
  searchParams: Promise<{
    q?: string;
    tur?: string;
    kategori?: string;
    para?: string;
    baslangic?: string;
    bitis?: string;
  }>;
}

export default async function TransactionsPage({
  searchParams,
}: TransactionsPageProps): Promise<React.ReactElement> {
  const params = await searchParams;
  const supabase = await createClient();
  const { data: claimsData } = await supabase.auth.getClaims();
  const userId = claimsData?.claims?.sub;

  if (!userId) {
    redirect("/giris");
  }

  const [{ data: profile }, { data: categoryRows }] = await Promise.all([
    supabase
      .from("profiles")
      .select("currency")
      .eq("id", userId)
      .maybeSingle<{ currency: string }>(),
    supabase
      .from("categories")
      .select("id, user_id, slug, name_tr, kind, is_essential, is_system, sort_order")
      .order("sort_order", { ascending: true })
      .order("name_tr", { ascending: true }),
  ]);

  const categories = (categoryRows ?? []) as Category[];
  const defaultCurrency = profile?.currency?.trim() || "TRY";
  const selectedCurrency =
    params.para && (FINANCE_CURRENCIES as readonly string[]).includes(params.para)
      ? params.para
      : "";

  let query = supabase
    .from("transactions")
    .select(
      "id, user_id, account_id, category_id, type, description, amount_minor, currency, occurred_at, is_approximate, source, created_at, updated_at",
    )
    .eq("user_id", userId)
    .order("occurred_at", { ascending: false })
    .order("created_at", { ascending: false })
    .limit(200);

  if (params.tur && (TRANSACTION_TYPES as readonly string[]).includes(params.tur)) {
    query = query.eq("type", params.tur);
  }
  if (params.kategori) {
    query = query.eq("category_id", params.kategori);
  }
  if (selectedCurrency) {
    query = query.eq("currency", selectedCurrency);
  }
  if (params.baslangic && isValidIsoDate(params.baslangic)) {
    query = query.gte("occurred_at", `${params.baslangic}T00:00:00.000Z`);
  }
  if (params.bitis && isValidIsoDate(params.bitis)) {
    query = query.lte("occurred_at", `${params.bitis}T23:59:59.999Z`);
  }
  if (params.q && params.q.trim().length > 0) {
    query = query.ilike("description", `%${params.q.trim()}%`);
  }

  const { data: txRows } = await query;
  const transactions = (txRows ?? []) as Transaction[];

  const summaryCurrency = selectedCurrency || defaultCurrency;
  let incomeMinor = 0;
  let outflowMinor = 0;
  for (const tx of transactions) {
    if (tx.currency.trim() !== summaryCurrency) continue;
    if (tx.type === "income") {
      incomeMinor += tx.amount_minor;
    } else {
      outflowMinor += tx.amount_minor;
    }
  }
  const netMinor = incomeMinor - outflowMinor;
  const todayIso = new Date().toISOString().slice(0, 10);

  return (
    <div className="space-y-8">
      <div className="space-y-1">
        <p className="text-xs font-medium uppercase tracking-wide text-accent">
          FAZ 3 · Finans Veri Modeli ve Manuel İşlemler
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-primary">İşlemler</h1>
        <p className="text-sm text-muted-foreground">
          Tüm tutarlar kuruş bazlı tam sayı (BIGINT) olarak saklanır; kayan noktalı (float) para
          hesabı yapılmaz.
        </p>
      </div>

      <section
        aria-label={`Seçili para birimi özeti (${summaryCurrency})`}
        className="grid gap-4 sm:grid-cols-3"
      >
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Toplam Gelir ({summaryCurrency})</CardDescription>
            <CardTitle className="text-2xl tabular-nums text-positive">
              {formatMinorToDisplay(incomeMinor, summaryCurrency)}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Toplam Çıkış / Birikim ({summaryCurrency})</CardDescription>
            <CardTitle className="text-2xl tabular-nums text-foreground">
              {formatMinorToDisplay(outflowMinor, summaryCurrency)}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Net Akış ({summaryCurrency})</CardDescription>
            <CardTitle
              className={`text-2xl tabular-nums ${netMinor >= 0 ? "text-positive" : "text-destructive"}`}
            >
              {formatMinorToDisplay(netMinor, summaryCurrency)}
            </CardTitle>
          </CardHeader>
        </Card>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Yeni İşlem Ekle</CardTitle>
          <CardDescription>
            Gelir, gider, borç ödemesi veya tasarruf hareketi ekleyin. Türkçe format (`1.250,50`)
            desteklenir.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <AddTransactionForm
            categories={categories}
            defaultCurrency={defaultCurrency}
            todayIso={todayIso}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>İşlem Geçmişi ve Filtreleme</CardTitle>
          <CardDescription>{transactions.length} kayıt listeleniyor.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <form method="get" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <Input name="q" defaultValue={params.q ?? ""} placeholder="Açıklama ara..." />
            <select
              name="tur"
              defaultValue={params.tur ?? ""}
              aria-label="Tür filtresi"
              className="flex h-10 rounded-lg border border-border bg-card px-3 text-sm"
            >
              <option value="">Tüm türler</option>
              {TRANSACTION_TYPES.map((type) => (
                <option key={type} value={type}>
                  {TRANSACTION_TYPE_LABELS[type]}
                </option>
              ))}
            </select>
            <select
              name="kategori"
              defaultValue={params.kategori ?? ""}
              aria-label="Kategori filtresi"
              className="flex h-10 rounded-lg border border-border bg-card px-3 text-sm"
            >
              <option value="">Tüm kategoriler</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name_tr}
                </option>
              ))}
            </select>
            <select
              name="para"
              defaultValue={selectedCurrency}
              aria-label="Para birimi filtresi"
              className="flex h-10 rounded-lg border border-border bg-card px-3 text-sm"
            >
              <option value="">Tüm birimler</option>
              {FINANCE_CURRENCIES.map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </select>
            <Input
              name="baslangic"
              type="date"
              defaultValue={params.baslangic ?? ""}
              aria-label="Başlangıç tarihi"
            />
            <div className="flex gap-2">
              <Input
                name="bitis"
                type="date"
                defaultValue={params.bitis ?? ""}
                aria-label="Bitiş tarihi"
              />
              <Button type="submit" variant="secondary">
                Filtrele
              </Button>
            </div>
          </form>

          <TransactionsList transactions={transactions} categories={categories} />
        </CardContent>
      </Card>
    </div>
  );
}
