import { test, expect } from "@playwright/test";

// Price is a median of all submissions for a spot, so it can drift across
// repeated runs against the same dev DB -- this doesn't assert an exact
// dollar figure, just that "price unknown" becomes a real price once a
// student submits one.
test("signed-in student can submit a price and see it reflected on re-search", async ({
  page,
}) => {
  const uniqueEmail = `price-test-${Date.now()}@example.com`;

  await page.goto("/signup");
  await page.getByLabel("Name").fill("Price Test Student");
  await page.getByLabel("Email").fill(uniqueEmail);
  await page.getByLabel("Password").fill("testpassword123");
  await page.getByRole("button", { name: "Sign up" }).click();
  await expect(page.getByText(uniqueEmail)).toBeVisible({ timeout: 10000 });

  async function searchUnionSquare() {
    await page.goto("/search");
    await page.getByPlaceholder("vegan lunch under $10 near Union Square").fill("anything");
    await page.getByRole("button", { name: "Search" }).click();
    await page.getByText("Search without the AI assistant instead").click();
    await page.getByLabel("Subway station").fill("14 St-Union Sq");
    await page.getByRole("button", { name: "Find spots" }).click();
  }

  await searchUnionSquare();
  const firstResult = page.getByRole("listitem").first();
  await expect(firstResult).toBeVisible({ timeout: 15000 });
  const spotName = (await firstResult.getByText(/\d+\. .+/).textContent())!.replace(
    /^\d+\.\s*/,
    "",
  );

  await firstResult.getByRole("button", { name: "💲 Add price" }).click();
  await page.getByLabel("What did you pay? (dollars)").fill("6.50");
  await firstResult.getByRole("button", { name: "Submit" }).click();
  await expect(firstResult.getByText("✓ Price added")).toBeVisible();

  await searchUnionSquare();
  const updatedListing = page.getByRole("listitem").filter({ hasText: spotName }).first();
  await expect(updatedListing).toBeVisible({ timeout: 15000 });
  await expect(updatedListing).not.toContainText("price unknown");
  await expect(updatedListing).toContainText("$");
});
