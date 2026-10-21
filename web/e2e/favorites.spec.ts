import { test, expect } from "@playwright/test";

test("signed-out visitor is prompted to sign in", async ({ page }) => {
  await page.goto("/favorites");
  await expect(page.getByText("to see your saved spots")).toBeVisible();
});

test("signed-in student can save a spot from search and unsave it from favorites", async ({
  page,
}) => {
  const uniqueEmail = `fav-test-${Date.now()}@example.com`;

  await page.goto("/signup");
  await page.getByLabel("Name").fill("Favorites Test Student");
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
  const spotName = (await firstResult.textContent())!.replace(/^\d+\.\s*/, "");

  await page.getByRole("button", { name: "Save to favorites" }).first().click();
  await expect(page.getByRole("button", { name: "Remove from favorites" }).first()).toBeVisible();

  await page.goto("/favorites");
  await expect(page.getByText(spotName)).toBeVisible();

  await page.getByRole("button", { name: "Remove from favorites" }).click();
  await expect(page.getByText("Nothing saved yet")).toBeVisible();
});
