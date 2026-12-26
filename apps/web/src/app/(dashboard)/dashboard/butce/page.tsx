import { redirect } from "next/navigation";
import type { Budget, Category, SavingsGoal } from "@ai-finance/shared-contracts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  AddBudgetForm,
  AddSavingsGoalForm,
  BudgetsList,
  SavingsGoalsList,
} from "@/features/finance/budgets-client";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function BudgetsAndGoalsPage(): Promise<React.ReactElement> {
  const supabase = await createClient();
  const { data: claimsData } = await supabase.auth.getClaims();
  const userId = claimsData?.claims?.sub;

  if (!userId) {
    redirect("/giris");
  }

  const [{ data: profile }, { data: categoryRows }, { data: budgetRows }, { data: goalRows }] =
    await Promise.all([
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
      supabase
        .from("budgets")
        .select(
          "id, user_id, category_id, period_start, period_end, limit_minor, currency, created_at, updated_at",
        )
        .eq("user_id", userId)
        .order("period_start", { ascending: false }),
      supabase
        .from("savings_goals")
        .select(
          "id, user_id, title, target_minor, current_minor, currency, target_date, status, created_at, updated_at",
        )
        .eq("user_id", userId)
        .order("created_at", { ascending: false }),
    ]);

  const defaultCurrency = profile?.currency?.trim() || "TRY";
  const now = new Date();
  const year = now.getUTCFullYear();
  const month = now.getUTCMonth();
  const periodStart = `${year}-${String(month + 1).padStart(2, "0")}-01`;
  const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const periodEnd = `${year}-${String(month + 1).padStart(2, "0")}-${String(lastDay).padStart(2, "0")}`;

  return (
    <div className="space-y-8">
      <div className="space-y-1">
        <p className="text-xs font-medium uppercase tracking-wide text-accent">
          FAZ 3 · Bütçe ve Tasarruf Hedefleri
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-primary">Bütçe ve Hedefler</h1>
        <p className="text-sm text-muted-foreground">
          Dönem veya kategori bazlı bütçe limitlerinizi ve ölçülebilir tasarruf hedeflerinizi
          yönetin.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Aylık / Dönemlik Bütçeler</CardTitle>
          <CardDescription>
            Genel veya kategori bazlı harcama üst limiti tanımlayın.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <AddBudgetForm
            categories={(categoryRows ?? []) as Category[]}
            defaultCurrency={defaultCurrency}
            periodStart={periodStart}
            periodEnd={periodEnd}
          />
          <BudgetsList
            budgets={(budgetRows ?? []) as Budget[]}
            categories={(categoryRows ?? []) as Category[]}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Tasarruf Hedefleri</CardTitle>
          <CardDescription>
            Hedef tutarlarınızı ve mevcut birikim ilerlemenizi takip edin.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <AddSavingsGoalForm defaultCurrency={defaultCurrency} />
          <SavingsGoalsList goals={(goalRows ?? []) as SavingsGoal[]} />
        </CardContent>
      </Card>
    </div>
  );
}
