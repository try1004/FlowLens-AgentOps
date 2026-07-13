import { describe, expect, test } from "vitest";

import {
  diagnosticsResponseSchema,
  timelineItemSchema,
} from "@/core/agentops/schemas";

const validTimelineItem = {
  seq: 5,
  timestamp: "2026-07-13T08:00:01+00:00",
  phase: "tool",
  event_type: "tool.error",
  component: "web_search",
  status: "error",
  summary: "Search provider rejected the request.",
  duration_ms: 420,
  span_id: "tool-5",
  parent_span_id: null,
  malformed: false,
  metadata: { tool_name: "web_search", error_type: "ToolException" },
};

const validDiagnostics = {
  run_id: "run-tool-error",
  thread_id: "thread-demo",
  status: "error",
  metrics: {
    duration_ms: 1240,
    total_events: 2,
    total_tokens: 816,
    tool_calls: 1,
    errors: 1,
    tool_call_count: 1,
    tool_error_count: 1,
    subagent_count: 0,
    subagent_error_count: 0,
    rollback_performed: false,
    final_status: "error",
    failure_category: "TOOL_ERROR",
    data_completeness: "complete",
    first_event_latency_ms: 20,
  },
  failure_attribution: {
    category: "TOOL_ERROR",
    primary_cause: "TOOL_ERROR",
    contributing_causes: [],
    phase: "tool",
    confidence: 0.8,
    root_cause: "Tool execution failed during the run.",
    evidence: [
      {
        seq: 5,
        event_type: "tool.error",
        summary: "Search provider rejected the request.",
        span_id: "tool-5",
        parent_span_id: null,
      },
    ],
    suggested_action: "Inspect the tool configuration and retry policy.",
  },
  items: [validTimelineItem],
  timeline: [validTimelineItem],
  has_more: false,
  next_after_seq: null,
  data_completeness: "complete",
  warnings: [],
};

describe("FlowLens AgentOps schemas", () => {
  test("diagnostics schema accepts a complete FlowLens response", () => {
    const result = diagnosticsResponseSchema.parse(validDiagnostics);

    expect(result.failure_attribution.primary_cause).toBe("TOOL_ERROR");
    expect(result.timeline[0]?.span_id).toBe("tool-5");
  });

  test("timeline schema rejects raw memory text recursively", () => {
    expect(() =>
      timelineItemSchema.parse({
        ...validTimelineItem,
        metadata: { nested: { memory_text: "private" } },
      }),
    ).toThrow(/sensitive/i);
  });

  test.each(["authorization", "api_key", "access_token", "cookie"])(
    "timeline schema rejects sensitive metadata key %s",
    (key) => {
      expect(() =>
        timelineItemSchema.parse({
          ...validTimelineItem,
          metadata: { [key]: "redacted-value" },
        }),
      ).toThrow(/sensitive/i);
    },
  );
});
