import { readFileSync } from "node:fs";
import path from "node:path";
import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { loginSchema, profileUpdateSchema, registerSchema } from "@/features/auth/schemas";
import { sanitizeNextPath } from "@/lib/security";
import { updateSession } from "@/lib/supabase/proxy";

describe("FAZ 2 Auth Validation, Security & Proxy Tests", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("blocks open redirects in sanitizeNextPath", () => {
    expect(sanitizeNextPath("/dashboard")).toBe("/dashboard");
    expect(sanitizeNextPath("/sifre-guncelle")).toBe("/sifre-guncelle");
    expect(sanitizeNextPath("//evil.example")).toBe("/dashboard");
    expect(sanitizeNextPath("https://evil.example/phish")).toBe("/dashboard");
    expect(sanitizeNextPath("/\\evil")).toBe("/dashboard");
    expect(sanitizeNextPath(null)).toBe("/dashboard");
  });

  it("validates Turkish auth and profile schemas", () => {
    expect(
      loginSchema.safeParse({ email: "user@example.com", password: "password123" }).success,
    ).toBe(true);
    expect(loginSchema.safeParse({ email: "bad", password: "123" }).success).toBe(false);

    expect(
      registerSchema.safeParse({
        fullName: "Ada Yılmaz",
        email: "ada@example.com",
        password: "strongPassword1",
        confirmPassword: "mismatchPassword",
        kvkkAccepted: true,
      }).success,
    ).toBe(false);

    expect(
      profileUpdateSchema.safeParse({
        fullName: "  Ada Yılmaz  ",
        currency: "TRY",
        timezone: "Europe/Istanbul",
        aiProcessingConsent: true,
      }),
    ).toEqual({
      success: true,
      data: {
        fullName: "Ada Yılmaz",
        currency: "TRY",
        timezone: "Europe/Istanbul",
        aiProcessingConsent: true,
      },
    });
  });

  it("redirects unauthenticated /dashboard requests to /giris when Supabase env is absent", async () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "");

    const dashRes = await updateSession(new NextRequest("http://localhost:3000/dashboard"));
    expect(dashRes.status).toBe(307);
    expect(dashRes.headers.get("location")).toBe("http://localhost:3000/giris?next=%2Fdashboard");

    const loginRes = await updateSession(new NextRequest("http://localhost:3000/giris"));
    expect(loginRes.status).toBe(200);
  });

  it("never references Supabase secret or service role keys in public env helper", () => {
    const envSource = readFileSync(
      path.resolve(import.meta.dirname, "../src/lib/supabase/env.ts"),
      "utf-8",
    );
    expect(envSource).not.toMatch(/SUPABASE_SECRET_KEY|SUPABASE_SERVICE_ROLE_KEY/);
  });
});
