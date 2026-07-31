import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { MetricsStrip } from "@/components/agentops/metrics-strip";
import type { RunMetrics, TimelineItem } from "@/core/agentops/types";

const metrics: RunMetrics = {
  duration_ms: 2400,
  total_events: 4,
  total_tokens: 1200,
  tool_calls: 0,
  errors: 1,
  tool_call_count: 0,
  tool_error_count: 0,
  subagent_count: 0,
  subagent_error_count: 0,
  rollback_performed: false,
  final_status: "success",
  failure_category: "MCP_TOOL_ERROR",
  data_completeness: "complete",
  first_event_latency_ms: 15,
};

const mcpTimeline: TimelineItem[] = [
  {
    seq: 1,
    timestamp: "2026-07-31T10:00:00.000Z",
    phase: "mcp",
    event_type: "mcp.tool.start",
    component: "sqlite_analytics_schema_overview",
    status: "running",
    summary: "SQLite Analytics tool started",
    duration_ms: null,
    span_id: "mcp-span",
    parent_span_id: "agent-span",
    malformed: false,
    metadata: {},
  },
  {
    seq: 2,
    timestamp: "2026-07-31T10:00:01.000Z",
    phase: "mcp",
    event_type: "mcp.tool.error",
    component: "sqlite_analytics_schema_overview",
    status: "error",
    summary: "SQLite Analytics tool rejected the query",
    duration_ms: 12,
    span_id: "mcp-span",
    parent_span_id: "agent-span",
    malformed: false,
    metadata: {},
  },
];

describe("MetricsStrip", () => {
  test("surfaces MCP activity and incidents separately", () => {
    render(<MetricsStrip metrics={metrics} timeline={mcpTimeline} />);

    expect(screen.getByText("2 events")).toBeVisible();
    expect(screen.getByText("1 incident")).toHaveClass(
      "agentops-metric-danger",
    );
  });
});
