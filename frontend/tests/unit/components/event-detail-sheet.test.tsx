import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

import { EventDetailSheet } from "@/components/agentops/event-detail-sheet";
import type { TimelineItem } from "@/core/agentops/types";

const item: TimelineItem = {
  seq: 7,
  timestamp: "2026-07-29T09:00:00.000Z",
  phase: "tool",
  component: "write_file",
  event_type: "tool.end",
  status: "success",
  summary: "Tool completed",
  duration_ms: 335,
  span_id: "span-7",
  parent_span_id: "span-3",
  malformed: false,
  metadata: { tool_name: "write_file", duration_ms: 335 },
};

describe("EventDetailSheet", () => {
  test("keeps safe metadata collapsed until requested", async () => {
    const user = userEvent.setup();
    render(<EventDetailSheet item={item} onClose={vi.fn()} />);

    const disclosure = screen.getByRole("button", { name: /safe metadata/i });
    expect(disclosure).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("tool_name")).not.toBeInTheDocument();

    await user.click(disclosure);

    expect(disclosure).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("tool_name")).toBeVisible();
  });

  test("summarizes MCP service and tool context before raw metadata", () => {
    render(
      <EventDetailSheet
        item={{
          ...item,
          phase: "mcp",
          event_type: "mcp.tool.end",
          component: "sqlite_analytics_query_readonly",
          metadata: {
            server_name: "sqlite-analytics",
            tool_name: "sqlite_analytics_query_readonly",
          },
        }}
        onClose={vi.fn()}
      />,
    );

    expect(screen.getByText("MCP context")).toBeVisible();
    expect(screen.getByText("MCP tool")).toBeVisible();
    expect(screen.getByText("sqlite-analytics")).toBeVisible();
    expect(screen.getByText("Tool lifecycle")).toBeVisible();
    expect(screen.getAllByText("mcp.tool.end")).toHaveLength(2);
  });
});
