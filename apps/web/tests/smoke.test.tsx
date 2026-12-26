import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { GET } from "@/app/api/health/route";
import HomePage from "@/app/page";
import { cn } from "@/lib/utils";

describe("FAZ 1 Frontend Smoke Tests", () => {
  it("renders the Turkish landing shell and financial disclaimer", () => {
    render(<HomePage />);
    expect(screen.getByRole("link", { name: "AI Finance Agent" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
    expect(screen.getByText(/yatırım, kredi, vergi/i)).toBeInTheDocument();
  });

  it("merges Tailwind classes cleanly with cn()", () => {
    expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4");
  });

  it("returns ok payload from GET /api/health", async () => {
    const response = await GET();
    expect(response.status).toBe(200);
    const data = (await response.json()) as { status: string; service: string };
    expect(data.status).toBe("ok");
    expect(data.service).toBe("web");
  });
});
