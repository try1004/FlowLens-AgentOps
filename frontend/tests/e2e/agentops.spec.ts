import { expect, test } from "@playwright/test";

test("AgentOps route opens Replay workspace without a model key", async ({
  page,
}) => {
  await page.goto("/agentops?mode=replay&scenario=tool-error");

  await expect(
    page.getByRole("heading", { name: "FlowLens AgentOps" }),
  ).toBeVisible();
  await expect(page.getByText("TOOL_ERROR")).toBeVisible();
  await expect(page.getByText("Execution Timeline")).toBeVisible();
});
