import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import { AgentOpsWorkspace } from "@/components/agentops/agentops-workspace";
import { DiagnosticsSourceProvider } from "@/core/agentops/context";
import { createReplayDiagnosticsSource } from "@/core/agentops/replay-source";

function renderWorkspace(initialScenarioId = "success") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const source = createReplayDiagnosticsSource(initialScenarioId);
  render(
    <QueryClientProvider client={queryClient}>
      <DiagnosticsSourceProvider source={source}>
        <AgentOpsWorkspace mode="replay" />
      </DiagnosticsSourceProvider>
    </QueryClientProvider>,
  );
  return source;
}

describe("AgentOpsWorkspace", () => {
  test("selecting a run loads its diagnostics", async () => {
    const user = userEvent.setup();
    renderWorkspace();

    await user.click(
      await screen.findByRole("button", { name: /tool error/i }),
    );

    expect(await screen.findByText("TOOL_ERROR")).toBeVisible();
  });

  test("phase filter hides unrelated events", async () => {
    const user = userEvent.setup();
    renderWorkspace("mcp-auth-error");

    expect(await screen.findByText("mcp.oauth.error")).toBeVisible();
    expect(screen.getByText("run.start")).toBeVisible();

    await user.click(screen.getByRole("button", { name: "MCP" }));

    expect(screen.getByText("mcp.oauth.error")).toBeVisible();
    expect(screen.queryByText("run.start")).not.toBeInTheDocument();
  });
});
