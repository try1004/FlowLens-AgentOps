import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

import {
  buildTraceRows,
  TraceWaterfall,
} from "@/components/agentops/trace-waterfall";
import type { TimelineItem } from "@/core/agentops/types";

const items: TimelineItem[] = [
  {
    seq: 1,
    timestamp: "2026-07-29T09:00:00.000Z",
    phase: "runtime",
    event_type: "run.start",
    component: "runtime",
    status: "running",
    summary: "Run accepted",
    duration_ms: 100,
    span_id: "root",
    parent_span_id: null,
    malformed: false,
    metadata: {},
  },
  {
    seq: 2,
    timestamp: "2026-07-29T09:00:00.100Z",
    phase: "tool",
    event_type: "tool.end",
    component: "fetch_url",
    status: "success",
    summary: "Source retrieved",
    duration_ms: 100,
    span_id: "child",
    parent_span_id: "root",
    malformed: false,
    metadata: {},
  },
  {
    seq: 3,
    timestamp: "2026-07-29T09:00:00.200Z",
    phase: "runtime",
    event_type: "run.end",
    component: "runtime",
    status: "success",
    summary: "Run completed",
    duration_ms: 0,
    span_id: "terminal",
    parent_span_id: "child",
    malformed: false,
    metadata: {},
  },
];

describe("TraceWaterfall", () => {
  test("projects timeline timestamps and span ancestry into trace rows", () => {
    const rows = buildTraceRows(items);

    expect(rows[0]).toMatchObject({
      offsetPercent: 0,
      widthPercent: 50,
      depth: 0,
    });
    expect(rows[1]).toMatchObject({
      offsetPercent: 50,
      widthPercent: 50,
      depth: 1,
    });
    expect(rows[2]).toMatchObject({
      offsetPercent: 98,
      widthPercent: 2,
      depth: 2,
    });
  });

  test("infers a visual duration from the next event when a timestamp is present", () => {
    const rows = buildTraceRows([
      { ...items[0]!, duration_ms: null },
      ...items.slice(1),
    ]);

    expect(rows[0]).toMatchObject({
      durationMs: 100,
      estimatedDuration: true,
      offsetPercent: 0,
    });
  });

  test("selects the source timeline event from a trace row", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(<TraceWaterfall items={items} onSelect={onSelect} />);

    await user.click(
      screen.getByRole("button", { name: "Trace event 2: tool.end" }),
    );

    expect(onSelect).toHaveBeenCalledWith(items[1]);
  });

  test("uses a chronological fallback when trace timing is invalid", () => {
    render(
      <TraceWaterfall
        items={[{ ...items[0]!, timestamp: "not-a-timestamp" }]}
      />,
    );

    expect(screen.getByText("Trace timing is unavailable")).toBeVisible();
  });
});
