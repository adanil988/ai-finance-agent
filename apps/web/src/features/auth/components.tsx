"use client";

import { useActionState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  loginAction,
  registerAction,
  requestPasswordResetAction,
  updatePasswordAction,
  updateProfileAction,
} from "./actions";
import {
  INITIAL_ACTION_STATE,
  SUPPORTED_CURRENCIES,
  SUPPORTED_TIMEZONES,
  type ActionState,
} from "./schemas";

function StatusMessage({ state }: { state: ActionState }): React.ReactElement | null {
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

export function LoginForm({ nextPath }: { nextPath?: string }): React.ReactElement {
  const [state, action, pending] = useActionState(loginAction, INITIAL_ACTION_STATE);

  return (
    <form action={action} className="space-y-4">
      {nextPath ? <input type="hidden" name="next" value={nextPath} /> : null}
      <StatusMessage state={state} />
      <div className="space-y-2">
        <Label htmlFor="email">E-posta</Label>
        <Input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          placeholder="ornek@alanadi.com"
          required
        />
      </div>
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label htmlFor="password">Şifre</Label>
          <Link href="/sifre-sifirla" className="text-xs font-medium text-accent hover:underline">
            Şifremi unuttum
          </Link>
        </div>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          placeholder="••••••••"
          required
        />
      </div>
      <Button type="submit" variant="accent" className="w-full" disabled={pending}>
        {pending ? "Giriş yapılıyor..." : "Giriş Yap"}
      </Button>
      <p className="text-center text-sm text-muted-foreground">
        Hesabınız yok mu?{" "}
        <Link href="/kayit" className="font-medium text-accent hover:underline">
          Kayıt olun
        </Link>
      </p>
    </form>
  );
}

export function RegisterForm(): React.ReactElement {
  const [state, action, pending] = useActionState(registerAction, INITIAL_ACTION_STATE);

  return (
    <form action={action} className="space-y-4">
      <StatusMessage state={state} />
      <div className="space-y-2">
        <Label htmlFor="fullName">Ad Soyad</Label>
        <Input
          id="fullName"
          name="fullName"
          type="text"
          autoComplete="name"
          placeholder="Adınız Soyadınız"
          required
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="email">E-posta</Label>
        <Input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          placeholder="ornek@alanadi.com"
          required
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="password">Şifre</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="new-password"
          placeholder="En az 8 karakter"
          minLength={8}
          required
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="confirmPassword">Şifre Tekrar</Label>
        <Input
          id="confirmPassword"
          name="confirmPassword"
          type="password"
          autoComplete="new-password"
          placeholder="Şifrenizi tekrar girin"
          minLength={8}
          required
        />
      </div>
      <label className="flex items-start gap-2.5 text-xs text-muted-foreground">
        <input
          type="checkbox"
          name="kvkkAccepted"
          className="mt-0.5 h-4 w-4 rounded border-border accent-accent"
          required
        />
        <span>
          Bu platformun lisanslı finansal danışmanlık sağlamadığını ve yalnızca finansal farkındalık
          amaçlı olduğunu anladım; gizlilik bilgilendirmesini kabul ediyorum.
        </span>
      </label>
      <Button type="submit" variant="accent" className="w-full" disabled={pending}>
        {pending ? "Hesap oluşturuluyor..." : "Hesap Oluştur"}
      </Button>
      <p className="text-center text-sm text-muted-foreground">
        Zaten hesabınız var mı?{" "}
        <Link href="/giris" className="font-medium text-accent hover:underline">
          Giriş yapın
        </Link>
      </p>
    </form>
  );
}

export function ResetPasswordForm(): React.ReactElement {
  const [state, action, pending] = useActionState(requestPasswordResetAction, INITIAL_ACTION_STATE);

  return (
    <form action={action} className="space-y-4">
      <StatusMessage state={state} />
      <div className="space-y-2">
        <Label htmlFor="email">Kayıtlı E-posta</Label>
        <Input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          placeholder="ornek@alanadi.com"
          required
        />
      </div>
      <Button type="submit" variant="accent" className="w-full" disabled={pending}>
        {pending ? "Bağlantı gönderiliyor..." : "Sıfırlama Bağlantısı Gönder"}
      </Button>
      <p className="text-center text-sm text-muted-foreground">
        <Link href="/giris" className="font-medium text-accent hover:underline">
          Giriş ekranına dön
        </Link>
      </p>
    </form>
  );
}

export function UpdatePasswordForm(): React.ReactElement {
  const [state, action, pending] = useActionState(updatePasswordAction, INITIAL_ACTION_STATE);

  return (
    <form action={action} className="space-y-4">
      <StatusMessage state={state} />
      <div className="space-y-2">
        <Label htmlFor="password">Yeni Şifre</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="new-password"
          placeholder="En az 8 karakter"
          minLength={8}
          required
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="confirmPassword">Yeni Şifre Tekrar</Label>
        <Input
          id="confirmPassword"
          name="confirmPassword"
          type="password"
          autoComplete="new-password"
          placeholder="Yeni şifrenizi tekrar girin"
          minLength={8}
          required
        />
      </div>
      <Button type="submit" variant="accent" className="w-full" disabled={pending}>
        {pending ? "Güncelleniyor..." : "Şifreyi Güncelle"}
      </Button>
      {state.status === "success" ? (
        <p className="text-center text-sm">
          <Link href="/dashboard" className="font-medium text-accent hover:underline">
            Panele git
          </Link>
        </p>
      ) : null}
    </form>
  );
}

interface ProfileFormProps {
  initialFullName: string | null;
  initialCurrency: string;
  initialTimezone: string;
  initialAiConsent: boolean;
}

export function ProfilePreferencesForm({
  initialFullName,
  initialCurrency,
  initialTimezone,
  initialAiConsent,
}: ProfileFormProps): React.ReactElement {
  const [state, action, pending] = useActionState(updateProfileAction, INITIAL_ACTION_STATE);

  return (
    <form action={action} className="space-y-4">
      <StatusMessage state={state} />
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2 sm:col-span-2">
          <Label htmlFor="fullName">Ad Soyad</Label>
          <Input
            id="fullName"
            name="fullName"
            defaultValue={initialFullName ?? ""}
            placeholder="Adınız Soyadınız"
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="currency">Varsayılan Para Birimi</Label>
          <select
            id="currency"
            name="currency"
            defaultValue={initialCurrency}
            className="flex h-10 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {SUPPORTED_CURRENCIES.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-2">
          <Label htmlFor="timezone">Saat Dilimi</Label>
          <select
            id="timezone"
            name="timezone"
            defaultValue={initialTimezone}
            className="flex h-10 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {SUPPORTED_TIMEZONES.map((tz) => (
              <option key={tz} value={tz}>
                {tz}
              </option>
            ))}
          </select>
        </div>
      </div>
      <label className="flex items-start gap-2.5 text-sm text-muted-foreground">
        <input
          type="checkbox"
          name="aiProcessingConsent"
          defaultChecked={initialAiConsent}
          className="mt-0.5 h-4 w-4 rounded border-border accent-accent"
        />
        <span>
          Metin analizlerinde finansal verilerimin yapay zekâ işleme adımlarından geçirilmesine açık
          rıza veriyorum. *(Geliştirme aşamasında yalnızca sentetik veri kullanınız.)*
        </span>
      </label>
      <Button type="submit" variant="default" disabled={pending}>
        {pending ? "Kaydediliyor..." : "Tercihleri Kaydet"}
      </Button>
    </form>
  );
}
