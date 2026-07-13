import { describe, expect, test } from "vitest";

import { replayScenarios } from "@/core/agentops/fixtures";
import { createReplayDiagnosticsSource } from "@/core/agentops/replay-source";
import {
  diagnosticsResponseSchema,
  runListPageSchema,
  timelinePageSchema,
} from "@/core/agentops/schemas";

describe("ReplayDiagnosticsSource", () => {
  test("replay registry contains every required diagnostic mode", () => {
    expect(replayScenarios.map((item) => item.primaryCause)).toEqual([
      "NONE",
      "TOOL_ERROR",
      "SUBAGENT_TIMEOUT",
      "GUARDRAIL_DENIED",
      "CHECKPOINT_ROLLBACK",
      "MCP_AUTH_ERROR",
      "MEMORY_ERROR",
    ]);
  });

  test("replay source returns the same parsed contracts as remote mode", async () => {
    const source = createReplayDiagnosticsSource("mcp-auth-error");
    const runs = runListPageSchema.parse(await source.listRuns({}));
    const selected = runs.items[0];

    expect(selected?.run_id).toBe("mcp-auth-error");
    expect(
      timelinePageSchema.parse(
        await source.getTimeline("demo-thread", "mcp-auth-error"),
      ),
    ).toBeTruthy();
    expect(
      diagnosticsResponseSchema.parse(
        await source.getDiagnostics("demo-thread", "mcp-auth-error"),
      ).failure_attribution.primary_cause,
    ).toBe("MCP_AUTH_ERROR");
  });

  test("replay responses are deep cloned", async () => {
    const source = createReplayDiagnosticsSource("tool-error");
    const first = await source.getDiagnostics("demo-thread", "tool-error");
    const originalSummary = first.timeline[0]?.summary;

    if (first.timeline[0]) first.timeline[0].summary = "mutated";

    const second = await source.getDiagnostics("demo-thread", "tool-error");
    expect(second.timeline[0]?.summary).toBe(originalSummary);
  });

  test("replay explanation is deterministic and never model-backed", async () => {
    const source = createReplayDiagnosticsSource("tool-error");

    const explanation = await source.explain(
      "demo-thread",
      "tool-error",
      "zh",
    );

    expect(explanation.status).toBe("replay");
    expect(explanation.model).toBeNull();
    expect(explanation.primary_cause).toBe("TOOL_ERROR");
  });
});
