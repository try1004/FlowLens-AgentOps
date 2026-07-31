import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { RunOverview } from "@/components/agentops/run-overview";
import type { RunSummary } from "@/core/agentops/types";

const run: RunSummary = {
  run_id: "run-mcp-incident",
  thread_id: "thread-mcp-incident",
  status: "success",
  created_at: "2026-07-29T12:00:00.000Z",
  updated_at: "2026-07-29T12:00:05.000Z",
  model_name: "deepseek-chat",
  total_tokens: 100,
  llm_call_count: 1,
  message_count: 2,
};

describe("RunOverview", () => {
  test("surfaces a successful run with a diagnosed MCP incident", () => {
    render(
      <RunOverview
        run={run}
        mode="remote"
        incidentCause="MCP_TOOL_ERROR"
      />,
    );

    expect(screen.getByText("Success with incident")).toBeVisible();
    expect(screen.getByText("MCP_TOOL_ERROR")).toBeVisible();
  });
});
