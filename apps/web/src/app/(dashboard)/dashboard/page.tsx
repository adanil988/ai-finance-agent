import Link from "next/link";
import { ArrowRight, Sparkles } from "lucide-react";
import { formatMinorToDisplay } from "@ai-finance/shared-contracts";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DashboardCharts,
  type CategoryChartDatum,
  type FlowChartDatum,
} from "@/features/dashboard/dashboard-charts";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

interface TxRow {
  id: string;
  type: "income" | "expense" | "debt_payment" | "saving";
  description: string;
  amount_minor: number;
  currency: string;
  occurred_at: string;
  category_id: string | null;
}

interface BudgetRow {
  limit_minor: number;
  currency: string;
}

interface GoalRow {
  target_minor: number;
  current_minor: number;
  currency: string;
}

interface CategoryRow {
  id: string;
  name_tr: string;
}

export default async function DashboardPage(): Promise<React.ReactElement> {
  const supabase = await createClient();

  const [txRes, budgetRes, goalRes, catRes] = await Promise.all([
    supabase
      .from("transactions")
      .select("id,type,description,amount_minor,currency,occurred_at,category_id")
      .order("occurred_at", { ascending: false })
      .limit(100),
    supabase.from("budgets").select("limit_minor,currency"),
    supabase.from("savings_goals").select("target_minor,current_minor,currency"),
    supabase.from("categories").select("id,name_tr"),
  ]);

  const transactions = (txRes.data ?? []) as TxRow[];
  const budgets = (budgetRes.data ?? []) as BudgetRow[];
  const goals = (goalRes.data ?? []) as GoalRow[];
  const categories = (catRes.data ?? []) as CategoryRow[];
  const catNames = new Map<string, string>(categories.map((c) => [c.id, c.name_tr]));

  let incomeMinor = 0;
  let expenseMinor = 0;
  let debtMinor = 0;
  let savingMinor = 0;
  const catTotals = new Map<string, number>();

  for (const tx of transactions) {
    if (tx.currency !== "TRY") continue;
    if (tx.type === "income") {
      incomeMinor += tx.amount_minor;
    } else if (tx.type === "expense") {
      expenseMinor += tx.amount_minor;
      const name = (tx.category_id ? catNames.get(tx.category_id) : undefined) ?? "Diğer";
      catTotals.set(name, (catTotals.get(name) ?? 0) + tx.amount_minor);
    } else if (tx.type === "debt_payment") {
      debtMinor += tx.amount_minor;
      const name = (tx.category_id ? catNames.get(tx.category_id) : undefined) ?? "Borç Ödemesi";
      catTotals.set(name, (catTotals.get(name) ?? 0) + tx.amount_minor);
    } else {
      savingMinor += tx.amount_minor;
    }
  }

  const netMinor = incomeMinor - expenseMinor - debtMinor;
  const savingsRatePct =
    incomeMinor > 0 ? Math.round(((netMinor > 0 ? netMinor : 0) * 100) / incomeMinor) : 0;

  const totalBudgetLimit = budgets
    .filter((b) => b.currency === "TRY")
    .reduce((acc, b) => acc + b.limit_minor, 0);
  const budgetUsePct =
    totalBudgetLimit > 0 ? Math.round(((expenseMinor + debtMinor) * 100) / totalBudgetLimit) : 0;

  const totalGoalTarget = goals
    .filter((g) => g.currency === "TRY")
    .reduce((acc, g) => acc + g.target_minor, 0);
  const totalGoalCurrent = goals
    .filter((g) => g.currency === "TRY")
    .reduce((acc, g) => acc + g.current_minor, 0);
  const goalPct = totalGoalTarget > 0 ? Math.round((totalGoalCurrent * 100) / totalGoalTarget) : 0;

  const flowData: FlowChartDatum[] = [
    { label: "Gelir", amount: Math.round(incomeMinor / 100), fill: "#059669" },
    { label: "Gider", amount: Math.round(expenseMinor / 100), fill: "#dc2626" },
    { label: "Borç", amount: Math.round(debtMinor / 100), fill: "#d97706" },
    { label: "Tasarruf", amount: Math.round(savingMinor / 100), fill: "#2563eb" },
  ];

  const categoryData: CategoryChartDatum[] = [...catTotals.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6)
    .map(([name, minor]) => ({ name, amount: Math.round(minor / 100) }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-primary">Finansal Genel Bakış</h1>
          <p className="text-sm text-muted-foreground">
            Deterministik toplamlar yalnızca TRY cinsindeki doğrulanmış kayıtlarınızdan hesaplanır.
          </p>
        </div>
        <Link href="/dashboard/asistan" className={buttonVariants()}>
          <Sparkles className="h-4 w-4" aria-hidden="true" />
          AI Analiz Başlat
        </Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[
          { label: "Toplam Gelir", value: formatMinorToDisplay(incomeMinor, "TRY") },
          { label: "Toplam Gider", value: formatMinorToDisplay(expenseMinor, "TRY") },
          { label: "Net Nakit Akışı", value: formatMinorToDisplay(netMinor, "TRY") },
          { label: "Tasarruf Oranı", value: incomeMinor > 0 ? `%${savingsRatePct}` : "—" },
          {
            label: "Bütçe Kullanımı",
            value: totalBudgetLimit > 0 ? `%${budgetUsePct}` : "Bütçe yok",
          },
          {
            label: "Hedef İlerlemesi",
            value: totalGoalTarget > 0 ? `%${goalPct}` : "Hedef yok",
          },
        ].map((kpi) => (
          <Card key={kpi.label}>
            <CardHeader className="pb-2">
              <CardDescription>{kpi.label}</CardDescription>
              <CardTitle className="text-2xl tabular-nums">{kpi.value}</CardTitle>
            </CardHeader>
          </Card>
        ))}
      </div>

      <DashboardCharts flowData={flowData} categoryData={categoryData} />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Son İşlemler</CardTitle>
              <CardDescription>En son eklenen 5 finansal kayıt.</CardDescription>
            </div>
            <Link
              href="/dashboard/islemler"
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              Tümü <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </CardHeader>
          <CardContent>
            {transactions.length === 0 ? (
              <p className="py-6 text-sm text-muted-foreground">
                Henüz kayıtlı işlem yok.{" "}
                <Link href="/dashboard/islemler" className="text-primary underline">
                  İlk işleminizi ekleyin
                </Link>{" "}
                veya CSV içe aktarın.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {transactions.slice(0, 5).map((tx) => (
                  <div
                    key={tx.id}
                    className="flex items-center justify-between gap-4 py-2.5 text-sm"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium">{tx.description}</p>
                      <p className="text-xs text-muted-foreground">
                        {tx.occurred_at.slice(0, 10)} ·{" "}
                        {(tx.category_id ? catNames.get(tx.category_id) : undefined) ?? "Diğer"}
                      </p>
                    </div>
                    <span className="shrink-0 font-semibold tabular-nums">
                      {tx.type === "income" ? "+" : "-"}
                      {formatMinorToDisplay(tx.amount_minor, tx.currency)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">AI Finans Asistanı</CardTitle>
            <CardDescription>
              Doğal dilde bütçeni yaz, riskleri ve tasarruf aksiyonlarını incele.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm text-muted-foreground">
            <p>
              Çok ajanlı akış: Extraction → Categorization → Finance Engine → Analysis → Risk →
              Savings Coach → Critic.
            </p>
            <Link
              href="/dashboard/asistan"
              className={buttonVariants({ variant: "outline", className: "w-full" })}
            >
              Asistana Git
            </Link>
            <p className="text-xs">
              Finansal farkındalık amaçlıdır; yatırım veya kredi tavsiyesi değildir.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
