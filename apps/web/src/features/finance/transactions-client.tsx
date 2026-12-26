"use client";

import { useActionState, useState, useTransition } from "react";
import {
  formatMinorToDisplay,
  formatMinorToInput,
  type Category,
  type Transaction,
} from "@ai-finance/shared-contracts";
import { Pencil, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  createTransactionAction,
  deleteTransactionAction,
  updateTransactionAction,
} from "./actions";
import {
  FINANCE_CURRENCIES,
  INITIAL_FINANCE_STATE,
  TRANSACTION_TYPES,
  TRANSACTION_TYPE_LABELS,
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

interface AddTransactionFormProps {
  categories: Category[];
  defaultCurrency: string;
  todayIso: string;
}

export function AddTransactionForm({
  categories,
  defaultCurrency,
  todayIso,
}: AddTransactionFormProps): React.ReactElement {
  const [state, action, pending] = useActionState(createTransactionAction, INITIAL_FINANCE_STATE);

  return (
    <form action={action} className="space-y-4">
      <ActionAlert state={state} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="space-y-1.5">
          <Label htmlFor="tx-type">İşlem Türü</Label>
          <select
            id="tx-type"
            name="type"
            defaultValue="expense"
            className="flex h-10 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {TRANSACTION_TYPES.map((type) => (
              <option key={type} value={type}>
                {TRANSACTION_TYPE_LABELS[type]}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5 sm:col-span-2 lg:col-span-2">
          <Label htmlFor="tx-desc">Açıklama</Label>
          <Input
            id="tx-desc"
            name="description"
            placeholder="Örn. Aylık market alışverişi"
            maxLength={500}
            required
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="tx-amount">Tutar (Türkçe format)</Label>
          <Input id="tx-amount" name="amount" inputMode="decimal" placeholder="1.250,50" required />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="tx-currency">Para Birimi</Label>
          <select
            id="tx-currency"
            name="currency"
            defaultValue={defaultCurrency}
            className="flex h-10 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {FINANCE_CURRENCIES.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="tx-date">Tarih</Label>
          <Input id="tx-date" name="occurredDate" type="date" defaultValue={todayIso} required />
        </div>

        <div className="space-y-1.5 sm:col-span-2">
          <Label htmlFor="tx-category">Kategori</Label>
          <select
            id="tx-category"
            name="categoryId"
            defaultValue=""
            className="flex h-10 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <option value="">Kategorisiz bırak</option>
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.name_tr}
              </option>
            ))}
          </select>
        </div>

        <label className="flex items-center gap-2 self-end pb-2 text-sm text-muted-foreground">
          <input
            type="checkbox"
            name="isApproximate"
            className="h-4 w-4 rounded border-border accent-accent"
          />
          Yaklaşık tutar
        </label>
      </div>

      <Button type="submit" variant="accent" disabled={pending}>
        {pending ? "Kaydediliyor..." : "İşlem Ekle"}
      </Button>
    </form>
  );
}

interface TransactionsListProps {
  transactions: Transaction[];
  categories: Category[];
}

function TransactionRowItem({
  tx,
  categories,
  categoryName,
}: {
  tx: Transaction;
  categories: Category[];
  categoryName: string;
}): React.ReactElement {
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [isDeleting, startDelete] = useTransition();
  const [editState, editAction, isSaving] = useActionState(
    updateTransactionAction,
    INITIAL_FINANCE_STATE,
  );

  const dateStr = tx.occurred_at.slice(0, 10);
  const isIncome = tx.type === "income";

  const handleConfirmDelete = () => {
    setDeleteError(null);
    startDelete(async () => {
      const result = await deleteTransactionAction(tx.id);
      if (result.status === "error") {
        setDeleteError(result.message);
      } else {
        setConfirmDelete(false);
      }
    });
  };

  if (editing) {
    return (
      <div className="rounded-lg border border-accent/40 bg-muted/40 p-4">
        <form action={editAction} className="space-y-3">
          <input type="hidden" name="id" value={tx.id} />
          <ActionAlert state={editState} />
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <select
              name="type"
              defaultValue={tx.type}
              aria-label="İşlem Türü"
              className="flex h-9 w-full rounded-lg border border-border bg-card px-3 text-sm"
            >
              {TRANSACTION_TYPES.map((type) => (
                <option key={type} value={type}>
                  {TRANSACTION_TYPE_LABELS[type]}
                </option>
              ))}
            </select>
            <Input
              name="description"
              defaultValue={tx.description}
              aria-label="Açıklama"
              className="h-9 sm:col-span-2"
              required
            />
            <Input
              name="amount"
              defaultValue={formatMinorToInput(tx.amount_minor)}
              aria-label="Tutar"
              inputMode="decimal"
              className="h-9"
              required
            />
            <select
              name="currency"
              defaultValue={tx.currency.trim()}
              aria-label="Para Birimi"
              className="flex h-9 w-full rounded-lg border border-border bg-card px-3 text-sm"
            >
              {FINANCE_CURRENCIES.map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </select>
            <Input
              name="occurredDate"
              type="date"
              defaultValue={dateStr}
              aria-label="Tarih"
              className="h-9"
              required
            />
            <select
              name="categoryId"
              defaultValue={tx.category_id ?? ""}
              aria-label="Kategori"
              className="flex h-9 w-full rounded-lg border border-border bg-card px-3 text-sm sm:col-span-2"
            >
              <option value="">Kategorisiz</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name_tr}
                </option>
              ))}
            </select>
            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                name="isApproximate"
                defaultChecked={tx.is_approximate}
                className="h-4 w-4 accent-accent"
              />
              Yaklaşık tutar
            </label>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" size="sm" variant="accent" disabled={isSaving}>
              {isSaving ? "Kaydediliyor..." : "Kaydet"}
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={() => setEditing(false)}>
              Kapat
            </Button>
          </div>
        </form>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium text-foreground">{tx.description}</span>
          <span className="rounded bg-muted px-2 py-0.5 text-xs text-muted-foreground">
            {TRANSACTION_TYPE_LABELS[tx.type]}
          </span>
          {tx.is_approximate ? (
            <span className="rounded bg-warning/15 px-2 py-0.5 text-xs font-medium text-warning">
              Yaklaşık
            </span>
          ) : null}
        </div>
        <p className="text-xs text-muted-foreground">
          {categoryName} · {dateStr}
        </p>
        {deleteError ? <p className="text-xs text-destructive">{deleteError}</p> : null}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 sm:justify-end">
        <span
          className={`text-sm font-semibold tabular-nums ${
            isIncome ? "text-positive" : "text-foreground"
          }`}
        >
          {isIncome ? "+" : "-"}
          {formatMinorToDisplay(tx.amount_minor, tx.currency.trim())}
        </span>

        {confirmDelete ? (
          <div className="flex items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="border-destructive/40 text-destructive hover:bg-destructive/10"
              onClick={handleConfirmDelete}
              disabled={isDeleting}
            >
              {isDeleting ? "Siliniyor..." : "Silmeyi Onayla"}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => setConfirmDelete(false)}
              disabled={isDeleting}
            >
              Vazgeç
            </Button>
          </div>
        ) : (
          <div className="flex items-center gap-1">
            <Button
              type="button"
              size="sm"
              variant="ghost"
              aria-label={`${tx.description} işlemini düzenle`}
              onClick={() => setEditing(true)}
            >
              <Pencil className="h-4 w-4" aria-hidden="true" />
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              aria-label={`${tx.description} işlemini sil`}
              onClick={() => setConfirmDelete(true)}
            >
              <Trash2 className="h-4 w-4 text-destructive" aria-hidden="true" />
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}

export function TransactionsList({
  transactions,
  categories,
}: TransactionsListProps): React.ReactElement {
  const categoryMap = new Map(categories.map((cat) => [cat.id, cat.name_tr]));

  if (transactions.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
        Bu filtreye uygun işlem bulunamadı. Yukarıdaki formdan ilk gelir veya gider kaydınızı
        ekleyebilirsiniz.
      </div>
    );
  }

  return (
    <div className="space-y-2.5">
      {transactions.map((tx) => (
        <TransactionRowItem
          key={tx.id}
          tx={tx}
          categories={categories}
          categoryName={
            tx.category_id ? (categoryMap.get(tx.category_id) ?? "Kategori") : "Kategorisiz"
          }
        />
      ))}
    </div>
  );
}
