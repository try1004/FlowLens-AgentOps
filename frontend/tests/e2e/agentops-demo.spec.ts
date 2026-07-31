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

test("desktop lets users drag the full trace and timeline divider", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByRole("button", { name: /tool error, error/i }).click();

  const divider = page.getByRole("separator", {
    name: "Resize trace and timeline panels",
  });
  const dividerBox = await divider.boundingBox();
  expect(dividerBox).not.toBeNull();
  expect(dividerBox?.height).toBeGreaterThanOrEqual(14);

  const tracePanel = page
    .locator("#agentops-vertical-layout > [data-panel]")
    .first();
  const initialSize = await tracePanel.evaluate(
    (panel) => panel.style.flexGrow,
  );

  const dragDividerAt = async (xOffset: number) => {
    const currentDividerBox = await divider.boundingBox();
    expect(currentDividerBox).not.toBeNull();
    await page.mouse.move(
      currentDividerBox!.x + xOffset,
      currentDividerBox!.y + currentDividerBox!.height / 2,
    );
    await page.mouse.down();
    await page.mouse.move(
      currentDividerBox!.x + xOffset,
      currentDividerBox!.y + currentDividerBox!.height / 2 + 35,
      { steps: 4 },
    );
    await page.mouse.up();
  };

  await dragDividerAt(8);
  const leftDragSize = await tracePanel.evaluate(
    (panel) => panel.style.flexGrow,
  );
  expect(leftDragSize).not.toBe(initialSize);

  await dragDividerAt(dividerBox!.width - 8);
  const rightDragSize = await tracePanel.evaluate(
    (panel) => panel.style.flexGrow,
  );
  expect(rightDragSize).not.toBe(leftDragSize);

  expect(rightDragSize).not.toBe(initialSize);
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

    const rootCause = page.getByRole("complementary", {
      name: "Root Cause",
    });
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
