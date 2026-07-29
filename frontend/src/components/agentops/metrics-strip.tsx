import type { RunMetrics, TimelineItem } from "@/core/agentops/types";

function durationLabel(durationMs: number | null): string {
  if (durationMs === null) return "--";
  if (durationMs < 1000) return `${durationMs} ms`;
  return `${(durationMs / 1000).toFixed(durationMs < 10000 ? 2 : 1)} s`;
}

export function MetricsStrip({
  metrics,
  timeline,
}: {
  metrics: RunMetrics;
  timeline: TimelineItem[];
}) {
  const mcpEvents = timeline.filter((item) => item.phase === "mcp").length;
  const memoryEvents = timeline.filter(
    (item) => item.phase === "memory",
  ).length;
  const cells = [
    ["Duration", durationLabel(metrics.duration_ms)],
    ["Tokens", metrics.total_tokens.toLocaleString()],
    [
      "Tools / Errors",
      `${metrics.tool_call_count} / ${metrics.tool_error_count}`,
    ],
    [
      "Subagents",
      `${metrics.subagent_count} / ${metrics.subagent_error_count}`,
    ],
    ["MCP", String(mcpEvents)],
    ["Memory", String(memoryEvents)],
    ["Status", metrics.final_status],
  ];

  return (
    <dl className="agentops-metrics grid min-h-20 grid-cols-2 border-b sm:grid-cols-4 xl:grid-cols-7">
      {cells.map(([label, value]) => (
        <div
          key={label}
          className="agentops-metric-cell flex min-w-28 flex-col justify-center border-r border-b px-5 py-3.5 last:border-r-0 sm:border-b-0"
        >
          <dt className="agentops-muted truncate text-[11px] font-medium uppercase">
            {label}
          </dt>
          <dd className="mt-1 truncate text-[15px] font-semibold capitalize tabular-nums">
            {value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
