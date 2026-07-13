import { chromium, expect } from "@playwright/test";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repositoryRoot = resolve(
  dirname(fileURLToPath(import.meta.url)),
  "../..",
);
const baseURL = process.env.FLOWLENS_DEMO_URL ?? "http://127.0.0.1:4173";
const launchOptions = process.env.PLAYWRIGHT_CHANNEL
  ? { channel: process.env.PLAYWRIGHT_CHANNEL }
  : {};

const browser = await chromium.launch(launchOptions);

async function capture({ compact, filename, viewport }) {
  const page = await browser.newPage({ viewport });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(baseURL);
  await page.addStyleTag({
    content:
      "*, *::before, *::after { animation-duration: 0s !important; transition-duration: 0s !important; caret-color: transparent !important; }",
  });

  if (compact) {
    await page.getByRole("button", { name: "Open run explorer" }).click();
  }
  await page.getByRole("button", { name: /tool error, error/i }).click();
  if (compact) {
    await page.getByRole("tab", { name: "Root cause" }).click();
  }

  await expect(page.getByText("TOOL_ERROR")).toBeVisible();
  await expect(page.getByLabel("Root Cause")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: resolve(repositoryRoot, "docs/assets", filename),
  });
  await page.close();
}

try {
  await capture({
    compact: false,
    filename: "flowlens-agentops-dashboard.png",
    viewport: { width: 1440, height: 900 },
  });
  await capture({
    compact: true,
    filename: "flowlens-agentops-mobile.png",
    viewport: { width: 390, height: 844 },
  });
} finally {
  await browser.close();
}
