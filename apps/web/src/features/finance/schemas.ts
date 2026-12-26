import { parseMoneyToMinor, parseNonNegativeMoneyToMinor } from "@ai-finance/shared-contracts";
import { z } from "zod";

export const FINANCE_CURRENCIES = ["TRY", "USD", "EUR"] as const;
export const TRANSACTION_TYPES = ["income", "expense", "debt_payment", "saving"] as const;
export const GOAL_STATUSES = ["active", "completed", "paused", "cancelled"] as const;

export const TRANSACTION_TYPE_LABELS: Record<(typeof TRANSACTION_TYPES)[number], string> = {
  income: "Gelir",
  expense: "Gider",
  debt_payment: "Borç / Kredi Ödemesi",
  saving: "Tasarruf",
};

export const GOAL_STATUS_LABELS: Record<(typeof GOAL_STATUSES)[number], string> = {
  active: "Aktif",
  completed: "Tamamlandı",
  paused: "Duraklatıldı",
  cancelled: "İptal Edildi",
};

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isValidIsoDate(value: string): boolean {
  if (!ISO_DATE_RE.test(value)) {
    return false;
  }
  const [yStr = "", mStr = "", dStr = ""] = value.split("-");
  const y = Number.parseInt(yStr, 10);
  const m = Number.parseInt(mStr, 10);
  const d = Number.parseInt(dStr, 10);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d;
}

const optionalUuidSchema = z
  .string()
  .trim()
  .optional()
  .transform((val) => (val && val.length > 0 ? val : null))
  .refine((val) => val === null || UUID_RE.test(val), "Geçerli bir kategori seçin.");

const positiveMoneyMinorSchema = z
  .string()
  .transform((raw) => parseMoneyToMinor(raw))
  .refine(
    (minor): minor is number => minor !== null,
    "Geçerli ve sıfırdan büyük bir tutar girin (ör. 1.250,50).",
  );

const nonNegativeMoneyMinorSchema = z
  .string()
  .transform((raw) => parseNonNegativeMoneyToMinor(raw))
  .refine(
    (minor): minor is number => minor !== null,
    "Geçerli bir tutar girin (0 veya üzeri, ör. 500,00).",
  );

const isoDateSchema = z
  .string()
  .trim()
  .refine(isValidIsoDate, "Geçerli bir tarih seçin (YYYY-AA-GG).");

const optionalIsoDateSchema = z
  .string()
  .trim()
  .optional()
  .transform((val) => (val && val.length > 0 ? val : null))
  .refine((val) => val === null || isValidIsoDate(val), "Geçerli bir hedef tarih seçin.");

export const createTransactionSchema = z.object({
  type: z.enum(TRANSACTION_TYPES, { error: "Geçerli bir işlem türü seçin." }),
  description: z
    .string()
    .trim()
    .min(1, "Açıklama boş bırakılamaz.")
    .max(500, "Açıklama en fazla 500 karakter olabilir."),
  amountMinor: positiveMoneyMinorSchema,
  currency: z.enum(FINANCE_CURRENCIES, { error: "Geçerli bir para birimi seçin." }),
  occurredDate: isoDateSchema,
  categoryId: optionalUuidSchema,
  isApproximate: z.boolean(),
});

export const updateTransactionSchema = createTransactionSchema.extend({
  id: z.string().regex(UUID_RE, "Geçersiz işlem kimliği."),
});

export const createBudgetSchema = z
  .object({
    categoryId: optionalUuidSchema,
    periodStart: isoDateSchema,
    periodEnd: isoDateSchema,
    limitMinor: positiveMoneyMinorSchema,
    currency: z.enum(FINANCE_CURRENCIES, { error: "Geçerli bir para birimi seçin." }),
  })
  .refine((data) => data.periodEnd >= data.periodStart, {
    message: "Bitiş tarihi başlangıç tarihinden önce olamaz.",
    path: ["periodEnd"],
  });

export const createSavingsGoalSchema = z.object({
  title: z
    .string()
    .trim()
    .min(1, "Hedef başlığı boş bırakılamaz.")
    .max(150, "Hedef başlığı en fazla 150 karakter olabilir."),
  targetMinor: positiveMoneyMinorSchema,
  currentMinor: nonNegativeMoneyMinorSchema,
  currency: z.enum(FINANCE_CURRENCIES, { error: "Geçerli bir para birimi seçin." }),
  targetDate: optionalIsoDateSchema,
});

export const updateSavingsGoalProgressSchema = z.object({
  id: z.string().regex(UUID_RE, "Geçersiz hedef kimliği."),
  currentMinor: nonNegativeMoneyMinorSchema,
  status: z.enum(GOAL_STATUSES, { error: "Geçerli bir durum seçin." }),
});

export interface FinanceActionState {
  status: "idle" | "error" | "success";
  message: string | null;
}

export const INITIAL_FINANCE_STATE: FinanceActionState = {
  status: "idle",
  message: null,
};
