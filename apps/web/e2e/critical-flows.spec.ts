import { expect, test } from "@playwright/test";

test.describe("AI Finance Agent E2E Smoke Flows", () => {
  test("landing page renders CTA and disclaimer", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("link", { name: /Hesap Oluştur/i })).toBeVisible();
    await expect(page.getByText(/finansal farkındalık/i).first()).toBeVisible();
  });

  test("unauthenticated users are redirected from protected dashboard routes", async ({ page }) => {
    for (const route of [
      "/dashboard",
      "/dashboard/asistan",
      "/dashboard/islemler",
      "/dashboard/butce",
      "/dashboard/ice-aktar",
      "/dashboard/raporlar",
      "/dashboard/ayarlar",
    ]) {
      const response = await page.goto(route);
      expect(response?.url()).toContain("/giris");
    }
  });
});
