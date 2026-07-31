import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

import { AgentOpsWorkspace } from "@/components/agentops/agentops-workspace";
import { DiagnosticsSourceProvider } from "@/core/agentops/context";
import { createReplayDiagnosticsSource } from "@/core/agentops/replay-source";

function renderWorkspace(initialScenarioId = "success", viewportWidth = 1024) {
  Object.defineProperty(window, "innerWidth", {
    configurable: true,
    value: viewportWidth,
  });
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
  test("shows selected run identity and diagnostics source", async () => {
    const user = userEvent.setup();
    renderWorkspace();

    await user.click(
      await screen.findByRole("button", { name: /tool error/i }),
    );

    expect(screen.getByRole("region", { name: "Run context" })).toBeVisible();
    expect(screen.getByText(/Thread:/)).toBeVisible();
    expect(screen.getByText("Replay data source")).toBeVisible();
  });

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

    expect(
      await screen.findByRole("button", {
        name: "Event 4: mcp.oauth.error",
      }),
    ).toBeVisible();
    expect(
      screen.getByRole("button", { name: "Event 1: run.start" }),
    ).toBeVisible();

    await user.click(screen.getByRole("button", { name: "MCP" }));

    expect(
      screen.getByRole("button", { name: "Event 4: mcp.oauth.error" }),
    ).toBeVisible();
    expect(
      screen.queryByRole("button", { name: "Event 1: run.start" }),
    ).not.toBeInTheDocument();
  });

  test("trace waterfall opens the matching redacted event", async () => {
    const user = userEvent.setup();
    renderWorkspace("tool-error");

    expect(
      await screen.findByRole("region", { name: "Execution trace" }),
    ).toBeVisible();

    await user.click(
      screen.getByRole("button", { name: "Trace event 4: tool.error" }),
    );

    expect(
      screen.getByRole("dialog", { name: /event 4 details/i }),
    ).toBeVisible();
    await user.click(screen.getByRole("button", { name: /safe metadata/i }));
    expect(screen.getByText("ToolException")).toBeVisible();
  });

  test("keeps long execution traces in their own scroll region", async () => {
    renderWorkspace("tool-error");

    expect(
      await screen.findByRole("region", { name: "Trace events" }),
    ).toHaveClass("overflow-y-auto");
  });

  test("exposes desktop workbench focus and layout reset controls", async () => {
    renderWorkspace("tool-error", 1280);

    expect(
      await screen.findByRole("button", { name: "Focus trace panel" }),
    ).toBeVisible();
    expect(
      screen.getByRole("button", { name: "Focus timeline panel" }),
    ).toBeVisible();
    expect(
      screen.getByRole("button", { name: "Focus root cause panel" }),
    ).toBeVisible();
    expect(
      screen.getByRole("button", { name: "Reset workbench layout" }),
    ).toBeVisible();
    expect(
      screen.getByRole("separator", {
        name: "Resize trace and timeline panels",
      }),
    ).toHaveClass("agentops-vertical-resize-handle");
  });

  test("keeps selected run and phase filter states accessible", async () => {
    const user = userEvent.setup();
    renderWorkspace("tool-error");

    const selectedRun = await screen.findByRole("button", {
      name: /tool error, error/i,
    });
    expect(selectedRun).toHaveAttribute("aria-pressed", "true");

    const toolFilter = await screen.findByRole("button", { name: /^Tool$/ });
    await user.click(toolFilter);

    expect(
      await screen.findByRole("button", { name: /^Tool$/ }),
    ).toHaveAttribute("aria-pressed", "true");
  });

  test("root cause evidence opens the matching redacted event", async () => {
    const user = userEvent.setup();
    renderWorkspace("tool-error");

    await user.click(
      await screen.findByRole("button", { name: /evidence event 4/i }),
    );

    expect(
      screen.getByRole("dialog", { name: /event 4 details/i }),
    ).toBeVisible();
    await user.click(screen.getByRole("button", { name: /safe metadata/i }));
    expect(screen.getByText("ToolException")).toBeVisible();
    expect(screen.queryByText(/secret/i)).not.toBeInTheDocument();
  });

  test("export uses the source export contract", async () => {
    const user = userEvent.setup();
    const source = renderWorkspace("tool-error");
    const exportSpy = vi.spyOn(source, "exportDiagnostics");
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(
      () => undefined,
    );
    const createObjectURL = vi.fn(() => "blob:flowlens-export");
    const revokeObjectURL = vi.fn();
    Object.defineProperties(URL, {
      createObjectURL: { configurable: true, value: createObjectURL },
      revokeObjectURL: { configurable: true, value: revokeObjectURL },
    });

    await user.click(
      await screen.findByRole("button", { name: /export diagnostics/i }),
    );

    expect(exportSpy).toHaveBeenCalledOnce();
    expect(createObjectURL).toHaveBeenCalledOnce();
    expect(revokeObjectURL).toHaveBeenCalledOnce();
  });
});
