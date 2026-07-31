import { render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

import { RunExplorer } from "@/components/agentops/run-explorer";
import type { RunSummary } from "@/core/agentops/types";

const incidentRun = {
  run_id: "run-incident",
  thread_id: "thread-incident",
  status: "success",
  created_at: "2026-01-02T00:00:00.000Z",
  updated_at: "2026-01-02T00:00:05.000Z",
  model_name: "test-model",
  total_tokens: 12,
  llm_call_count: 1,
  message_count: 2,
  diagnostic_category: "MCP_TOOL_ERROR",
} as RunSummary;

describe("RunExplorer", () => {
  test("marks a successful run with an unrecovered incident as failed", () => {
    render(
      <RunExplorer
        runs={[incidentRun]}
        selectedRunId={incidentRun.run_id}
        search=""
        statusFilter="all"
        isLoading={false}
        error={null}
        onSearchChange={vi.fn()}
        onStatusFilterChange={vi.fn()}
        onSelect={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("button", {
        name: /run incident, success with incident: mcp_tool_error/i,
      }),
    ).toBeVisible();
  });
});
