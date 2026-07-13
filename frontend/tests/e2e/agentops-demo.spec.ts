import { expect, test } from "@playwright/test";

test("static demo switches diagnostic scenarios", async ({ page }) => {
  await page.goto("/");

  await page.getByRole("button", { name: /mcp auth error/i }).click();

  await expect(page.getByText("MCP_AUTH_ERROR")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Event 4: mcp.oauth.error" }),
  ).toBeVisible();
});
