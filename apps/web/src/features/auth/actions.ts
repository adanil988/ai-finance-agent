"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { sanitizeNextPath } from "@/lib/security";
import { isSupabaseConfigured } from "@/lib/supabase/env";
import { createClient } from "@/lib/supabase/server";
import {
  type ActionState,
  loginSchema,
  profileUpdateSchema,
  registerSchema,
  resetPasswordSchema,
  updatePasswordSchema,
} from "./schemas";

function firstIssueMessage(issues: ReadonlyArray<{ message: string }>): string {
  return issues[0]?.message ?? "Girilen bilgileri kontrol edin.";
}

function getAppUrl(): string {
  return (process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000").replace(/\/+$/, "");
}

function mapAuthError(code: string | undefined): string {
  switch (code) {
    case "invalid_credentials":
      return "E-posta veya şifre hatalı.";
    case "email_not_confirmed":
      return "E-posta adresiniz henüz doğrulanmamış. Lütfen gelen kutunuzu kontrol edin.";
    case "user_already_exists":
      return "Bu e-posta adresi ile zaten bir hesap bulunuyor.";
    case "over_email_send_rate_limit":
    case "over_request_rate_limit":
      return "Çok fazla deneme yapıldı. Lütfen biraz bekleyip tekrar deneyin.";
    case "weak_password":
      return "Şifreniz güvenlik gereksinimlerini karşılamıyor. Daha güçlü bir şifre seçin.";
    default:
      return "İşlem şu anda tamamlanamadı. Lütfen bilgilerinizi kontrol edip tekrar deneyin.";
  }
}

export async function loginAction(
  _prevState: ActionState,
  formData: FormData,
): Promise<ActionState> {
  if (!isSupabaseConfigured()) {
    return { status: "error", message: "Kimlik doğrulama servisi henüz yapılandırılmadı." };
  }

  const parsed = loginSchema.safeParse({
    email: formData.get("email"),
    password: formData.get("password"),
    next: formData.get("next") ?? undefined,
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssueMessage(parsed.error.issues) };
  }

  const supabase = await createClient();
  const { error } = await supabase.auth.signInWithPassword({
    email: parsed.data.email,
    password: parsed.data.password,
  });

  if (error) {
    return { status: "error", message: mapAuthError(error.code) };
  }

  revalidatePath("/", "layout");
  redirect(sanitizeNextPath(parsed.data.next, "/dashboard"));
}

export async function registerAction(
  _prevState: ActionState,
  formData: FormData,
): Promise<ActionState> {
  if (!isSupabaseConfigured()) {
    return { status: "error", message: "Kimlik doğrulama servisi henüz yapılandırılmadı." };
  }

  const parsed = registerSchema.safeParse({
    fullName: formData.get("fullName"),
    email: formData.get("email"),
    password: formData.get("password"),
    confirmPassword: formData.get("confirmPassword"),
    kvkkAccepted: formData.get("kvkkAccepted") === "on",
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssueMessage(parsed.error.issues) };
  }

  const supabase = await createClient();
  const { data, error } = await supabase.auth.signUp({
    email: parsed.data.email,
    password: parsed.data.password,
    options: {
      data: {
        full_name: parsed.data.fullName,
      },
      emailRedirectTo: `${getAppUrl()}/auth/confirm`,
    },
  });

  if (error) {
    return { status: "error", message: mapAuthError(error.code) };
  }

  // E-posta doğrulaması kapalıysa oturum doğrudan açılır.
  if (data.session) {
    revalidatePath("/", "layout");
    redirect("/dashboard");
  }

  return {
    status: "success",
    message:
      "Hesabınız oluşturuldu. Giriş yapmadan önce e-posta adresinize gönderilen doğrulama bağlantısına tıklayın.",
  };
}

export async function requestPasswordResetAction(
  _prevState: ActionState,
  formData: FormData,
): Promise<ActionState> {
  if (!isSupabaseConfigured()) {
    return { status: "error", message: "Kimlik doğrulama servisi henüz yapılandırılmadı." };
  }

  const parsed = resetPasswordSchema.safeParse({
    email: formData.get("email"),
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssueMessage(parsed.error.issues) };
  }

  const supabase = await createClient();
  const { error } = await supabase.auth.resetPasswordForEmail(parsed.data.email, {
    redirectTo: `${getAppUrl()}/auth/confirm?next=/sifre-guncelle`,
  });

  if (error && error.code === "over_email_send_rate_limit") {
    return { status: "error", message: mapAuthError(error.code) };
  }

  // Hesap var/yok bilgisini sızdırmamak için her durumda aynı güvenli yanıt döndürülür.
  return {
    status: "success",
    message:
      "Bu e-posta adresi sistemimizde kayıtlıysa şifre sıfırlama bağlantısı gönderildi. Lütfen gelen kutunuzu kontrol edin.",
  };
}

export async function updatePasswordAction(
  _prevState: ActionState,
  formData: FormData,
): Promise<ActionState> {
  if (!isSupabaseConfigured()) {
    return { status: "error", message: "Kimlik doğrulama servisi henüz yapılandırılmadı." };
  }

  const parsed = updatePasswordSchema.safeParse({
    password: formData.get("password"),
    confirmPassword: formData.get("confirmPassword"),
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssueMessage(parsed.error.issues) };
  }

  const supabase = await createClient();
  const { data: claimsData } = await supabase.auth.getClaims();
  if (!claimsData?.claims?.sub) {
    return {
      status: "error",
      message: "Şifrenizi güncellemek için geçerli bir kurtarma oturumu gerekiyor.",
    };
  }

  const { error } = await supabase.auth.updateUser({
    password: parsed.data.password,
  });

  if (error) {
    return { status: "error", message: mapAuthError(error.code) };
  }

  revalidatePath("/", "layout");
  return {
    status: "success",
    message: "Şifreniz başarıyla güncellendi. Panel sayfasına geçebilirsiniz.",
  };
}

export async function updateProfileAction(
  _prevState: ActionState,
  formData: FormData,
): Promise<ActionState> {
  if (!isSupabaseConfigured()) {
    return { status: "error", message: "Veritabanı bağlantısı henüz yapılandırılmadı." };
  }

  const parsed = profileUpdateSchema.safeParse({
    fullName: formData.get("fullName") ?? "",
    currency: formData.get("currency"),
    timezone: formData.get("timezone"),
    aiProcessingConsent: formData.get("aiProcessingConsent") === "on",
  });

  if (!parsed.success) {
    return { status: "error", message: firstIssueMessage(parsed.error.issues) };
  }

  const supabase = await createClient();
  const { data: claimsData } = await supabase.auth.getClaims();
  const userId = claimsData?.claims?.sub;

  if (!userId) {
    return { status: "error", message: "Oturumunuz sona erdi. Lütfen tekrar giriş yapın." };
  }

  const { error } = await supabase
    .from("profiles")
    .update({
      full_name: parsed.data.fullName,
      currency: parsed.data.currency,
      timezone: parsed.data.timezone,
      ai_processing_consent: parsed.data.aiProcessingConsent,
    })
    .eq("id", userId);

  if (error) {
    return { status: "error", message: "Profil ayarları kaydedilirken bir hata oluştu." };
  }

  revalidatePath("/dashboard");
  return { status: "success", message: "Profil tercihleriniz kaydedildi." };
}
