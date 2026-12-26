import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

const DEFAULT_BACKEND_URL = "http://127.0.0.1:8000";

function getBackendBaseUrl(): string {
  return (
    process.env.BACKEND_INTERNAL_URL ||
    process.env.BACKEND_BASE_URL ||
    DEFAULT_BACKEND_URL
  ).replace(/\/+$/, "");
}

export async function proxyToBackend(
  path: string,
  init: RequestInit = {},
): Promise<NextResponse | Response> {
  const supabase = await createClient();
  const { data: claimsData } = await supabase.auth.getClaims();
  if (!claimsData?.claims?.sub) {
    return NextResponse.json(
      { error: { code: "UNAUTHORIZED", message: "Oturum açmanız gerekiyor." } },
      { status: 401 },
    );
  }

  const { data: sessionData } = await supabase.auth.getSession();
  const accessToken = sessionData.session?.access_token;
  if (!accessToken) {
    return NextResponse.json(
      { error: { code: "UNAUTHORIZED", message: "Geçerli erişim anahtarı bulunamadı." } },
      { status: 401 },
    );
  }

  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${accessToken}`);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  try {
    const response = await fetch(`${getBackendBaseUrl()}${path}`, {
      ...init,
      headers,
      cache: "no-store",
    });

    const contentType = response.headers.get("content-type") || "application/json";
    if (contentType.includes("application/pdf")) {
      const buffer = await response.arrayBuffer();
      return new Response(buffer, {
        status: response.status,
        headers: {
          "Content-Type": "application/pdf",
          "Content-Disposition":
            response.headers.get("content-disposition") || 'attachment; filename="rapor.pdf"',
          "Cache-Control": "no-store",
        },
      });
    }

    const bodyText = await response.text();
    return new Response(bodyText, {
      status: response.status,
      headers: { "Content-Type": contentType, "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json(
      {
        error: {
          code: "BACKEND_UNAVAILABLE",
          message: "Analiz servisine şu anda ulaşılamıyor. Lütfen tekrar deneyin.",
        },
      },
      { status: 503 },
    );
  }
}
