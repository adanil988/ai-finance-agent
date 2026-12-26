"use server";

import { revalidatePath } from "next/cache";
import { isSupabaseConfigured } from "@/lib/supabase/env";
import { createClient } from "@/lib/supabase/server";
import {
  type FinanceActionState,
  createBudgetSchema,
  createSavingsGoalSchema,
  createTransactionSchema,
  updateSavingsGoalProgressSchema,
  updateTransactionSchema,
} from "./schemas";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function firstIssue(issues: ReadonlyArray<{ message: string }>): string {
  return issues[0]?.message ?? "Girilen bilgileri kontrol edin.";
}

async function requireAuthenticatedClient() {
  if (!isSupabaseConfigured()) {
    return { error: "Veritabanı bağlantısı henüz yapılandırılmadı." } as const;
  }
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  const userId = data?.claims?.sub;
  if (!userId) {
    return { error: "Oturumunuz sona erdi. Lütfen tekrar giriş yapın." } as const;
  }
  return { supabase, userId } as const;
}

export async function createTransactionAction(
  _prevState: FinanceActionState,
  formData: FormData,
): Promise<FinanceActionState> {
  const auth = await requireAuthenticatedClient();
  if ("error" in auth) {
    return { status: "error", message: auth.error ?? "Yetkisiz işlem." };
  }

  const parsed = createTransactionSchema.safeParse({
    type: formData.get("type"),
    description: formData.get("description"),
    amountMinor: formData.get("amount") ?? "",
    currency: formData.get("currency"),
    occurredDate: formData.get("occurredDate"),
    categoryId: formData.get("categoryId")?.toString() ?? "",
    isApproximate: formData.get("isApproximate") === "on",
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssue(parsed.error.issues) };
  }

  const { error } = await auth.supabase.from("transactions").insert({
    user_id: auth.userId,
    category_id: parsed.data.categoryId,
    type: parsed.data.type,
    description: parsed.data.description,
    amount_minor: parsed.data.amountMinor,
    currency: parsed.data.currency,
    occurred_at: `${parsed.data.occurredDate}T12:00:00.000Z`,
    is_approximate: parsed.data.isApproximate,
    source: "manual",
  });

  if (error) {
    return {
      status: "error",
      message: "İşlem kaydedilirken bir hata oluştu. Kategori ve tutar bilgilerini kontrol edin.",
    };
  }

  revalidatePath("/dashboard");
  revalidatePath("/dashboard/islemler");
  return { status: "success", message: "İşlem başarıyla eklendi." };
}

export async function updateTransactionAction(
  _prevState: FinanceActionState,
  formData: FormData,
): Promise<FinanceActionState> {
  const auth = await requireAuthenticatedClient();
  if ("error" in auth) {
    return { status: "error", message: auth.error ?? "Yetkisiz işlem." };
  }

  const parsed = updateTransactionSchema.safeParse({
    id: formData.get("id"),
    type: formData.get("type"),
    description: formData.get("description"),
    amountMinor: formData.get("amount") ?? "",
    currency: formData.get("currency"),
    occurredDate: formData.get("occurredDate"),
    categoryId: formData.get("categoryId")?.toString() ?? "",
    isApproximate: formData.get("isApproximate") === "on",
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssue(parsed.error.issues) };
  }

  const { error } = await auth.supabase
    .from("transactions")
    .update({
      category_id: parsed.data.categoryId,
      type: parsed.data.type,
      description: parsed.data.description,
      amount_minor: parsed.data.amountMinor,
      currency: parsed.data.currency,
      occurred_at: `${parsed.data.occurredDate}T12:00:00.000Z`,
      is_approximate: parsed.data.isApproximate,
    })
    .eq("id", parsed.data.id)
    .eq("user_id", auth.userId);

  if (error) {
    return { status: "error", message: "İşlem güncellenemedi." };
  }

  revalidatePath("/dashboard");
  revalidatePath("/dashboard/islemler");
  return { status: "success", message: "İşlem güncellendi." };
}

export async function deleteTransactionAction(id: string): Promise<FinanceActionState> {
  if (!UUID_RE.test(id)) {
    return { status: "error", message: "Geçersiz işlem kimliği." };
  }
  const auth = await requireAuthenticatedClient();
  if ("error" in auth) {
    return { status: "error", message: auth.error ?? "Yetkisiz işlem." };
  }

  const { error } = await auth.supabase
    .from("transactions")
    .delete()
    .eq("id", id)
    .eq("user_id", auth.userId);

  if (error) {
    return { status: "error", message: "İşlem silinirken bir hata oluştu." };
  }

  revalidatePath("/dashboard");
  revalidatePath("/dashboard/islemler");
  return { status: "success", message: "İşlem silindi." };
}

export async function createBudgetAction(
  _prevState: FinanceActionState,
  formData: FormData,
): Promise<FinanceActionState> {
  const auth = await requireAuthenticatedClient();
  if ("error" in auth) {
    return { status: "error", message: auth.error ?? "Yetkisiz işlem." };
  }

  const parsed = createBudgetSchema.safeParse({
    categoryId: formData.get("categoryId")?.toString() ?? "",
    periodStart: formData.get("periodStart"),
    periodEnd: formData.get("periodEnd"),
    limitMinor: formData.get("limit") ?? "",
    currency: formData.get("currency"),
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssue(parsed.error.issues) };
  }

  const { error } = await auth.supabase.from("budgets").insert({
    user_id: auth.userId,
    category_id: parsed.data.categoryId,
    period_start: parsed.data.periodStart,
    period_end: parsed.data.periodEnd,
    limit_minor: parsed.data.limitMinor,
    currency: parsed.data.currency,
  });

  if (error) {
    const isDuplicate = error.code === "23505";
    return {
      status: "error",
      message: isDuplicate
        ? "Bu dönem ve kategori için aynı para biriminde zaten bir bütçe tanımlı."
        : "Bütçe kaydedilirken bir hata oluştu.",
    };
  }

  revalidatePath("/dashboard");
  revalidatePath("/dashboard/butce");
  return { status: "success", message: "Bütçe oluşturuldu." };
}

export async function deleteBudgetAction(id: string): Promise<FinanceActionState> {
  if (!UUID_RE.test(id)) {
    return { status: "error", message: "Geçersiz bütçe kimliği." };
  }
  const auth = await requireAuthenticatedClient();
  if ("error" in auth) {
    return { status: "error", message: auth.error ?? "Yetkisiz işlem." };
  }

  const { error } = await auth.supabase
    .from("budgets")
    .delete()
    .eq("id", id)
    .eq("user_id", auth.userId);

  if (error) {
    return { status: "error", message: "Bütçe silinemedi." };
  }

  revalidatePath("/dashboard");
  revalidatePath("/dashboard/butce");
  return { status: "success", message: "Bütçe silindi." };
}

export async function createSavingsGoalAction(
  _prevState: FinanceActionState,
  formData: FormData,
): Promise<FinanceActionState> {
  const auth = await requireAuthenticatedClient();
  if ("error" in auth) {
    return { status: "error", message: auth.error ?? "Yetkisiz işlem." };
  }

  const parsed = createSavingsGoalSchema.safeParse({
    title: formData.get("title"),
    targetMinor: formData.get("target") ?? "",
    currentMinor: formData.get("current") ?? "0",
    currency: formData.get("currency"),
    targetDate: formData.get("targetDate")?.toString() ?? "",
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssue(parsed.error.issues) };
  }

  const initialStatus =
    parsed.data.currentMinor >= parsed.data.targetMinor ? "completed" : "active";

  const { error } = await auth.supabase.from("savings_goals").insert({
    user_id: auth.userId,
    title: parsed.data.title,
    target_minor: parsed.data.targetMinor,
    current_minor: parsed.data.currentMinor,
    currency: parsed.data.currency,
    target_date: parsed.data.targetDate,
    status: initialStatus,
  });

  if (error) {
    return { status: "error", message: "Tasarruf hedefi kaydedilemedi." };
  }

  revalidatePath("/dashboard");
  revalidatePath("/dashboard/butce");
  return { status: "success", message: "Tasarruf hedefi oluşturuldu." };
}

export async function updateSavingsGoalProgressAction(
  _prevState: FinanceActionState,
  formData: FormData,
): Promise<FinanceActionState> {
  const auth = await requireAuthenticatedClient();
  if ("error" in auth) {
    return { status: "error", message: auth.error ?? "Yetkisiz işlem." };
  }

  const parsed = updateSavingsGoalProgressSchema.safeParse({
    id: formData.get("id"),
    currentMinor: formData.get("current") ?? "0",
    status: formData.get("status"),
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssue(parsed.error.issues) };
  }

  const { error } = await auth.supabase
    .from("savings_goals")
    .update({
      current_minor: parsed.data.currentMinor,
      status: parsed.data.status,
    })
    .eq("id", parsed.data.id)
    .eq("user_id", auth.userId);

  if (error) {
    return { status: "error", message: "Hedef ilerlemesi güncellenemedi." };
  }

  revalidatePath("/dashboard");
  revalidatePath("/dashboard/butce");
  return { status: "success", message: "Hedef güncellendi." };
}

export async function deleteSavingsGoalAction(id: string): Promise<FinanceActionState> {
  if (!UUID_RE.test(id)) {
    return { status: "error", message: "Geçersiz hedef kimliği." };
  }
  const auth = await requireAuthenticatedClient();
  if ("error" in auth) {
    return { status: "error", message: auth.error ?? "Yetkisiz işlem." };
  }

  const { error } = await auth.supabase
    .from("savings_goals")
    .delete()
    .eq("id", id)
    .eq("user_id", auth.userId);

  if (error) {
    return { status: "error", message: "Hedef silinemedi." };
  }

  revalidatePath("/dashboard");
  revalidatePath("/dashboard/butce");
  return { status: "success", message: "Hedef silindi." };
}
