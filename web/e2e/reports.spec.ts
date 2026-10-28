import { test, expect } from "@playwright/test";

test("signed-in student can report a spot from search", async ({ page }) => {
  const uniqueEmail = `report-test-${Date.now()}@example.com`;

  await page.goto("/signup");
  await page.getByLabel("Name").fill("Report Test Student");
  await page.getByLabel("Email").fill(uniqueEmail);
  await page.getByLabel("Password").fill("testpassword123");
  await page.getByRole("button", { name: "Sign up" }).click();
  await expect(page.getByText(uniqueEmail)).toBeVisible({ timeout: 10000 });

  await page.goto("/search");
  await page.getByPlaceholder("vegan lunch under $10 near Union Square").fill("anything");
  await page.getByRole("button", { name: "Search" }).click();
  await page.getByText("Search without the AI assistant instead").click();
  await page.getByLabel("Subway station").fill("34 St-Penn Station");
  await page.getByRole("button", { name: "Find spots" }).click();

  const firstResult = page.getByText(/\d+\. .+/).first();
  await expect(firstResult).toBeVisible({ timeout: 15000 });

  await page.getByRole("button", { name: "⚑ Report" }).first().click();
  await page.getByLabel("Issue").first().selectOption("wrong_price");
  await page.getByRole("button", { name: "Submit" }).first().click();

  await expect(page.getByText("⚑ Reported").first()).toBeVisible();
});
