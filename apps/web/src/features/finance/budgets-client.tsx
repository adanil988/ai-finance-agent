"use client";

import { useActionState, useState, useTransition } from "react";
import {
  computePercentageInt,
  formatMinorToDisplay,
  formatMinorToInput,
  type Budget,
  type Category,
  type SavingsGoal,
} from "@ai-finance/shared-contracts";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  createBudgetAction,
  createSavingsGoalAction,
  deleteBudgetAction,
  deleteSavingsGoalAction,
  updateSavingsGoalProgressAction,
} from "./actions";
import {
  FINANCE_CURRENCIES,
  GOAL_STATUSES,
  GOAL_STATUS_LABELS,
  INITIAL_FINANCE_STATE,
  type FinanceActionState,
} from "./schemas";

function ActionAlert({ state }: { state: FinanceActionState }): React.ReactElement | null {
  if (!state.message) return null;
  const isError = state.status === "error";
  return (
    <div
      role={isError ? "alert" : "status"}
      className={
        isError
          ? "rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
          : "rounded-lg border border-positive/30 bg-positive/10 px-3 py-2 text-sm text-positive"
      }
    >
      {state.message}
    </div>
  );
}

export function AddBudgetForm({
  categories,
  defaultCurrency,
  periodStart,
  periodEnd,
}: {
  categories: Category[];
  defaultCurrency: string;
  periodStart: string;
  periodEnd: string;
}): React.ReactElement {
  const [state, action, pending] = useActionState(createBudgetAction, INITIAL_FINANCE_STATE);

  return (
    <form action={action} className="space-y-4">
      <ActionAlert state={state} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="space-y-1.5 lg:col-span-2">
          <Label htmlFor="budget-category">Kategori (Opsiyonel)</Label>
          <select
            id="budget-category"
            name="categoryId"
            defaultValue=""
            className="flex h-10 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm"
          >
            <option value="">Genel Dönem Bütçesi</option>
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name_tr}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="budget-limit">Limit Tutarı</Label>
          <Input
            id="budget-limit"
            name="limit"
            inputMode="decimal"
            placeholder="7.500,00"
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="budget-currency">Para Birimi</Label>
          <select
            id="budget-currency"
            name="currency"
            defaultValue={defaultCurrency}
            className="flex h-10 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm"
          >
            {FINANCE_CURRENCIES.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="budget-start">Başlangıç</Label>
          <Input
            id="budget-start"
            name="periodStart"
            type="date"
            defaultValue={periodStart}
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="budget-end">Bitiş</Label>
          <Input id="budget-end" name="periodEnd" type="date" defaultValue={periodEnd} required />
        </div>
      </div>
      <Button type="submit" variant="accent" disabled={pending}>
        {pending ? "Kaydediliyor..." : "Bütçe Ekle"}
      </Button>
    </form>
  );
}

function BudgetRow({
  budget,
  categoryName,
}: {
  budget: Budget;
  categoryName: string;
}): React.ReactElement {
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [isDeleting, startDelete] = useTransition();

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <p className="font-medium text-foreground">{categoryName}</p>
        <p className="text-xs text-muted-foreground">
          {budget.period_start} – {budget.period_end}
        </p>
      </div>
      <div className="flex items-center gap-3">
        <span className="text-sm font-semibold tabular-nums">
          {formatMinorToDisplay(budget.limit_minor, budget.currency.trim())}
        </span>
        {confirmDelete ? (
          <div className="flex items-center gap-1.5">
            <Button
              size="sm"
              variant="outline"
              className="border-destructive/40 text-destructive"
              disabled={isDeleting}
              onClick={() => startDelete(async () => void (await deleteBudgetAction(budget.id)))}
            >
              Onayla
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setConfirmDelete(false)}>
              Vazgeç
            </Button>
          </div>
        ) : (
          <Button
            size="sm"
            variant="ghost"
            aria-label={`${categoryName} bütçesini sil`}
            onClick={() => setConfirmDelete(true)}
          >
            <Trash2 className="h-4 w-4 text-destructive" aria-hidden="true" />
          </Button>
        )}
      </div>
    </div>
  );
}

export function BudgetsList({
  budgets,
  categories,
}: {
  budgets: Budget[];
  categories: Category[];
}): React.ReactElement {
  const catMap = new Map(categories.map((c) => [c.id, c.name_tr]));

  if (budgets.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
        Henüz tanımlı bütçe bulunmuyor.
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {budgets.map((budget) => (
        <BudgetRow
          key={budget.id}
          budget={budget}
          categoryName={
            budget.category_id
              ? (catMap.get(budget.category_id) ?? "Kategori")
              : "Genel Dönem Bütçesi"
          }
        />
      ))}
    </div>
  );
}

export function AddSavingsGoalForm({
  defaultCurrency,
}: {
  defaultCurrency: string;
}): React.ReactElement {
  const [state, action, pending] = useActionState(createSavingsGoalAction, INITIAL_FINANCE_STATE);

  return (
    <form action={action} className="space-y-4">
      <ActionAlert state={state} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="space-y-1.5 lg:col-span-2">
          <Label htmlFor="goal-title">Hedef Adı</Label>
          <Input
            id="goal-title"
            name="title"
            placeholder="Örn. 3 Aylık Acil Durum Birikimi"
            maxLength={150}
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="goal-target">Hedef Tutar</Label>
          <Input
            id="goal-target"
            name="target"
            inputMode="decimal"
            placeholder="20.000,00"
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="goal-current">Mevcut Birikim</Label>
          <Input
            id="goal-current"
            name="current"
            inputMode="decimal"
            defaultValue="0,00"
            placeholder="0,00"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="goal-currency">Para Birimi</Label>
          <select
            id="goal-currency"
            name="currency"
            defaultValue={defaultCurrency}
            className="flex h-10 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm"
          >
            {FINANCE_CURRENCIES.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="goal-date">Hedef Tarih (Opsiyonel)</Label>
          <Input id="goal-date" name="targetDate" type="date" />
        </div>
      </div>
      <Button type="submit" variant="default" disabled={pending}>
        {pending ? "Kaydediliyor..." : "Hedef Oluştur"}
      </Button>
    </form>
  );
}

function GoalCard({ goal }: { goal: SavingsGoal }): React.ReactElement {
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [isDeleting, startDelete] = useTransition();
  const [state, action, pending] = useActionState(
    updateSavingsGoalProgressAction,
    INITIAL_FINANCE_STATE,
  );
  const pct = computePercentageInt(goal.current_minor, goal.target_minor);
  const currency = goal.currency.trim();

  return (
    <div className="space-y-3 rounded-lg border border-border bg-card p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-foreground">{goal.title}</p>
          <p className="text-xs text-muted-foreground">
            {GOAL_STATUS_LABELS[goal.status]}
            {goal.target_date ? ` · Hedef tarih: ${goal.target_date}` : ""}
          </p>
        </div>
        <span className="text-sm font-semibold tabular-nums text-accent">%{pct}</span>
      </div>

      <div
        className="h-2 w-full overflow-hidden rounded-full bg-muted"
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`${goal.title} ilerleme`}
      >
        <div
          className="h-full rounded-full bg-accent transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>

      <p className="text-xs text-muted-foreground tabular-nums">
        {formatMinorToDisplay(goal.current_minor, currency)} /{" "}
        {formatMinorToDisplay(goal.target_minor, currency)}
      </p>

      <ActionAlert state={state} />
      <form action={action} className="flex flex-wrap items-end gap-2">
        <input type="hidden" name="id" value={goal.id} />
        <div className="space-y-1">
          <Label htmlFor={`goal-cur-${goal.id}`} className="text-xs">
            Mevcut Birikim
          </Label>
          <Input
            id={`goal-cur-${goal.id}`}
            name="current"
            inputMode="decimal"
            defaultValue={formatMinorToInput(goal.current_minor)}
            className="h-9 w-36"
            required
          />
        </div>
        <div className="space-y-1">
          <Label htmlFor={`goal-st-${goal.id}`} className="text-xs">
            Durum
          </Label>
          <select
            id={`goal-st-${goal.id}`}
            name="status"
            defaultValue={goal.status}
            className="flex h-9 rounded-lg border border-border bg-card px-2.5 text-sm"
          >
            {GOAL_STATUSES.map((st) => (
              <option key={st} value={st}>
                {GOAL_STATUS_LABELS[st]}
              </option>
            ))}
          </select>
        </div>
        <Button type="submit" size="sm" variant="secondary" disabled={pending}>
          {pending ? "..." : "Güncelle"}
        </Button>

        {confirmDelete ? (
          <>
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="border-destructive/40 text-destructive"
              disabled={isDeleting}
              onClick={() => startDelete(async () => void (await deleteSavingsGoalAction(goal.id)))}
            >
              Onayla
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setConfirmDelete(false)}>
              Vazgeç
            </Button>
          </>
        ) : (
          <Button
            type="button"
            size="sm"
            variant="ghost"
            aria-label={`${goal.title} hedefini sil`}
            onClick={() => setConfirmDelete(true)}
          >
            <Trash2 className="h-4 w-4 text-destructive" aria-hidden="true" />
          </Button>
        )}
      </form>
    </div>
  );
}

export function SavingsGoalsList({ goals }: { goals: SavingsGoal[] }): React.ReactElement {
  if (goals.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
        Henüz bir tasarruf hedefi eklemediniz.
      </div>
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-2">
      {goals.map((goal) => (
        <GoalCard key={goal.id} goal={goal} />
      ))}
    </div>
  );
}
