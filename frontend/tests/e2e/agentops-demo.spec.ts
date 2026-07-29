import { expect, test } from "@playwright/test";

const viewports = [
  { name: "desktop", width: 1440, height: 900 },
  { name: "tablet", width: 1024, height: 768 },
  { name: "mobile", width: 390, height: 844 },
] as const;

test("static demo switches diagnostic scenarios", async ({ page }) => {
  const clientErrors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") clientErrors.push(message.text());
  });
  page.on("pageerror", (error) => clientErrors.push(error.message));

  await page.goto("/");

  await page.getByRole("button", { name: /mcp auth error/i }).click();

  await expect(page.getByText("MCP_AUTH_ERROR")).toBeVisible();
  await expect(
    page.getByRole("button", {
      name: "Event 4: mcp.oauth.error",
      exact: true,
    }),
  ).toBeVisible();
  expect(clientErrors).toEqual([]);
});

for (const viewport of viewports) {
  test(`${viewport.name} layout keeps diagnostics usable`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize(viewport);
    await page.goto("/");

    if (viewport.width < 1100) {
      await page.getByRole("button", { name: "Open run explorer" }).click();
      await expect(
        page.getByRole("dialog", { name: "Run Explorer drawer" }),
      ).toBeVisible();
      await page.getByRole("button", { name: /tool error, error/i }).click();
      await expect(
        page.getByRole("dialog", { name: "Run Explorer drawer" }),
      ).toBeHidden();
    } else {
      await page.getByRole("button", { name: /tool error, error/i }).click();
    }

    await expect(page.getByText("Duration", { exact: true })).toBeVisible();

    if (viewport.width < 1100) {
      await page.getByRole("tab", { name: "Trace" }).click();
    }
    const trace = page.getByLabel("Execution trace");
    await trace.scrollIntoViewIfNeeded();
    await expect(trace).toBeVisible();
    await page
      .getByRole("button", { name: "Trace event 4: tool.error" })
      .click();
    await expect(
      page.getByRole("dialog", { name: "Event 4 details" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Close event details" }).click();

    const timelineHeading = page.getByRole("heading", {
      name: "Execution Timeline",
    });
    if (viewport.width < 1100) {
      await page.getByRole("tab", { name: "Timeline" }).click();
    }
    await timelineHeading.scrollIntoViewIfNeeded();
    await expect(timelineHeading).toBeVisible();

    if (viewport.width < 1100) {
      await page.getByRole("tab", { name: "Root cause" }).click();
    }

    const rootCause = page.getByLabel("Root Cause");
    await rootCause.scrollIntoViewIfNeeded();
    await expect(rootCause).toBeVisible();
    await expect(page.getByText("TOOL_ERROR")).toBeVisible();

    const evidence = page.getByRole("button", { name: "Evidence event 4" });
    await evidence.scrollIntoViewIfNeeded();
    await evidence.click();
    await expect(
      page.getByRole("dialog", { name: "Event 4 details" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Close event details" }).click();

    const hasHorizontalOverflow = await page
      .locator("body")
      .evaluate((body) => body.scrollWidth > body.clientWidth);
    expect(hasHorizontalOverflow).toBe(false);

    await page.screenshot({
      path: testInfo.outputPath(`agentops-${viewport.name}.png`),
    });
  });
}
