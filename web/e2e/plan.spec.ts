import { test, expect } from "@playwright/test";

test("signed-out visitor is prompted to sign in", async ({ page }) => {
  await page.goto("/plan");
  await expect(page.getByText("to build a weekly meal plan")).toBeVisible();
  await expect(
    page.getByText("to build a weekly meal plan").getByRole("link", { name: "Sign in" }),
  ).toBeVisible();
});

test("signed-in student can draft and save a weekly plan", async ({ page }) => {
  const uniqueEmail = `plan-test-${Date.now()}@example.com`;

  await page.goto("/signup");
  await page.getByLabel("Name").fill("Plan Test Student");
  await page.getByLabel("Email").fill(uniqueEmail);
  await page.getByLabel("Password").fill("testpassword123");
  await page.getByRole("button", { name: "Sign up" }).click();

  await expect(page.getByText(uniqueEmail)).toBeVisible({ timeout: 10000 });

  await page.goto("/plan");
  await page.getByPlaceholder("e.g. 14 St-Union Sq").first().fill("34 St-Penn Station");
  await page.getByRole("button", { name: "Draft my plan" }).click();

  await expect(page.getByText(/Monday:/)).toBeVisible({ timeout: 15000 });
  await expect(page.getByText(/-minute walk/).first()).toBeVisible();

  await page.getByRole("button", { name: "Save plan" }).click();
  await expect(page.getByRole("button", { name: "Saved!" })).toBeVisible({ timeout: 10000 });
});
