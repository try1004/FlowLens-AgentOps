import { render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

import { DiagnosticsPanel } from "@/components/agentops/diagnostics-panel";
import { DiagnosticsSourceProvider } from "@/core/agentops/context";
import type { DiagnosticsSource } from "@/core/agentops/source";
import type { FailureAttribution } from "@/core/agentops/types";

const source = { mode: "remote" } as DiagnosticsSource;

const failure: FailureAttribution = {
  category: "MCP_TOOL_ERROR",
  primary_cause: "MCP_TOOL_ERROR",
  contributing_causes: [],
  phase: "mcp",
  confidence: 0.8,
  root_cause: "MCP tool execution failed.",
  evidence: [],
  suggested_action: "Inspect MCP tool arguments.",
};

describe("DiagnosticsPanel", () => {
  test("renders a diagnosed root cause with error styling", () => {
    render(
      <DiagnosticsSourceProvider source={source}>
        <DiagnosticsPanel
          failure={failure}
          threadId="thread-1"
          runId="run-1"
          onEvidenceSelect={vi.fn()}
        />
      </DiagnosticsSourceProvider>,
    );

    expect(screen.getByText("MCP_TOOL_ERROR")).toHaveClass(
      "text-[var(--agentops-danger)]",
    );
    expect(screen.getByText("Rule-based")).toHaveClass(
      "agentops-status-danger",
    );
  });
});
