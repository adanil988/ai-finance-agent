import { z } from "zod";

export const SUPPORTED_CURRENCIES = ["TRY", "USD", "EUR"] as const;
export const SUPPORTED_TIMEZONES = [
  "Europe/Istanbul",
  "Europe/London",
  "Europe/Berlin",
  "UTC",
] as const;

export const loginSchema = z.object({
  email: z.email("Geçerli bir e-posta adresi girin."),
  password: z.string().min(6, "Şifre en az 6 karakter olmalıdır."),
  next: z.string().optional(),
});

export const registerSchema = z
  .object({
    fullName: z
      .string()
      .trim()
      .min(2, "Ad soyad en az 2 karakter olmalıdır.")
      .max(100, "Ad soyad en fazla 100 karakter olabilir."),
    email: z.email("Geçerli bir e-posta adresi girin."),
    password: z
      .string()
      .min(8, "Şifre en az 8 karakter olmalıdır.")
      .max(72, "Şifre en fazla 72 karakter olabilir."),
    confirmPassword: z.string(),
    kvkkAccepted: z.literal(true, {
      error: "Devam etmek için gizlilik ve yapay zekâ bilgilendirmesini onaylayın.",
    }),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Şifreler eşleşmiyor.",
    path: ["confirmPassword"],
  });

export const resetPasswordSchema = z.object({
  email: z.email("Geçerli bir e-posta adresi girin."),
});

export const updatePasswordSchema = z
  .object({
    password: z
      .string()
      .min(8, "Yeni şifre en az 8 karakter olmalıdır.")
      .max(72, "Şifre en fazla 72 karakter olabilir."),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Şifreler eşleşmiyor.",
    path: ["confirmPassword"],
  });

export const profileUpdateSchema = z.object({
  fullName: z
    .string()
    .trim()
    .max(100, "Ad soyad en fazla 100 karakter olabilir.")
    .transform((value) => (value.length === 0 ? null : value)),
  currency: z.enum(SUPPORTED_CURRENCIES, {
    error: "Geçerli bir para birimi seçin.",
  }),
  timezone: z.enum(SUPPORTED_TIMEZONES, {
    error: "Geçerli bir saat dilimi seçin.",
  }),
  aiProcessingConsent: z.boolean(),
});

export interface ActionState {
  status: "idle" | "error" | "success";
  message: string | null;
}

export const INITIAL_ACTION_STATE: ActionState = {
  status: "idle",
  message: null,
};
