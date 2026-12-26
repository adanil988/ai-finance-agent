import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import nextConfig from "../next.config";
import LandingPage from "../src/app/page";

describe("Landing page & security headers", () => {
  it("renders Turkish landing CTA and financial advice disclaimer", () => {
    render(<LandingPage />);
    expect(screen.getByRole("link", { name: "AI Finance Agent" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Hesap Oluştur/i })).toHaveAttribute("href", "/kayit");
    expect(screen.getByText(/yatırım, kredi, vergi/i)).toBeInTheDocument();
  });

  it("configures strict security headers including CSP and X-Frame-Options", async () => {
    expect(nextConfig.headers).toBeDefined();
    const groups = await nextConfig.headers!();
    const headerNames = new Set((groups[0]?.headers ?? []).map((h) => h.key));
    expect(headerNames.has("Content-Security-Policy")).toBe(true);
    expect(headerNames.has("X-Frame-Options")).toBe(true);
    expect(headerNames.has("X-Content-Type-Options")).toBe(true);
    expect(headerNames.has("Referrer-Policy")).toBe(true);
  });
});
