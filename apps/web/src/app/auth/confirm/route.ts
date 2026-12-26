import type { EmailOtpType } from "@supabase/supabase-js";
import { type NextRequest, NextResponse } from "next/server";
import { sanitizeNextPath } from "@/lib/security";
import { isSupabaseConfigured } from "@/lib/supabase/env";
import { createClient } from "@/lib/supabase/server";

const ALLOWED_OTP_TYPES: ReadonlySet<string> = new Set([
  "signup",
  "invite",
  "magiclink",
  "recovery",
  "email_change",
  "email",
]);

export async function GET(request: NextRequest): Promise<NextResponse> {
  const { searchParams } = new URL(request.url);
  const tokenHash = searchParams.get("token_hash");
  const typeParam = searchParams.get("type");
  const rawNext = searchParams.get("next");

  const defaultTarget = typeParam === "recovery" ? "/sifre-guncelle" : "/dashboard";
  const safeNext = sanitizeNextPath(rawNext, defaultTarget);

  const redirectTo = request.nextUrl.clone();
  redirectTo.pathname = safeNext;
  redirectTo.search = "";

  if (!isSupabaseConfigured()) {
    console.error("Auth confirm invoked without Supabase public configuration");
    redirectTo.pathname = "/giris";
    redirectTo.searchParams.set("hata", "config");
    return NextResponse.redirect(redirectTo);
  }

  if (tokenHash && typeParam && ALLOWED_OTP_TYPES.has(typeParam)) {
    try {
      const supabase = await createClient();
      const { error } = await supabase.auth.verifyOtp({
        type: typeParam as EmailOtpType,
        token_hash: tokenHash,
      });

      if (!error) {
        return NextResponse.redirect(redirectTo);
      }
      console.error("OTP verification failed", { code: error.code ?? error.name });
    } catch (error) {
      console.error("Auth confirm handler error", error);
    }
  }

  redirectTo.pathname = "/giris";
  redirectTo.searchParams.set("hata", "dogrulama");
  return NextResponse.redirect(redirectTo);
}
