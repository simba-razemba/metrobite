import { test, expect } from "@playwright/test";

// ANTHROPIC_API_KEY isn't set in dev/test environments, so /search/parse
// returns 503 and the UI falls back to manual filters. This exercises that
// whole path against the real seeded local database (api/app/seed/run.py).
test("manual search fallback finds ranked spots near a real station", async ({ page }) => {
  await page.goto("/search");

  await page.getByPlaceholder("vegan lunch under $10 near Union Square").fill("anything");
  await page.getByRole("button", { name: "Search" }).click();

  await expect(page.getByText("Search assistant is not configured")).toBeVisible();

  await page.getByText("Search without the AI assistant instead").click();

  const stationInput = page.getByLabel("Subway station");
  await stationInput.fill("34 St-Penn Station");
  await page.getByRole("button", { name: "Find spots" }).click();

  await expect(page.getByText(/\d+\. .+/).first()).toBeVisible({ timeout: 15000 });
  await expect(page.getByText(/-minute walk/).first()).toBeVisible();
  await expect(page.locator(".maplibregl-map")).toBeVisible();
});

test("manual search shows a clear message for an unknown station", async ({ page }) => {
  await page.goto("/search");

  await page.getByPlaceholder("vegan lunch under $10 near Union Square").fill("anything");
  await page.getByRole("button", { name: "Search" }).click();
  await page.getByText("Search without the AI assistant instead").click();

  await page.getByLabel("Subway station").fill("Not A Real Station Xyz");
  await page.getByRole("button", { name: "Find spots" }).click();

  await expect(page.getByText(/No subway station matching/)).toBeVisible();
});
