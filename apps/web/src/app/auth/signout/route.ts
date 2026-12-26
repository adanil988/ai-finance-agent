import { revalidatePath } from "next/cache";
import { type NextRequest, NextResponse } from "next/server";
import { isSupabaseConfigured } from "@/lib/supabase/env";
import { createClient } from "@/lib/supabase/server";

export async function POST(request: NextRequest): Promise<NextResponse> {
  try {
    if (isSupabaseConfigured()) {
      const supabase = await createClient();
      const { data } = await supabase.auth.getClaims();

      if (data?.claims?.sub) {
        await supabase.auth.signOut();
      }
    }

    revalidatePath("/", "layout");
    return NextResponse.redirect(new URL("/giris", request.url), { status: 302 });
  } catch (error) {
    console.error("Sign out handler failed", error);
    return NextResponse.redirect(new URL("/giris?hata=cikis", request.url), { status: 302 });
  }
}
