import type { RunMetrics, TimelineItem } from "@/core/agentops/types";

type MetricCell = {
  label: string;
  value: string;
  detail?: string;
  detailClassName?: string;
};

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
  const mcpIncidents = timeline.filter(
    (item) => item.phase === "mcp" && item.status === "error",
  ).length;
  const memoryEvents = timeline.filter(
    (item) => item.phase === "memory",
  ).length;
  const cells: MetricCell[] = [
    { label: "Duration", value: durationLabel(metrics.duration_ms) },
    { label: "Tokens", value: metrics.total_tokens.toLocaleString() },
    {
      label: "Tools / Errors",
      value: `${metrics.tool_call_count} / ${metrics.tool_error_count}`,
    },
    {
      label: "Subagents",
      value: `${metrics.subagent_count} / ${metrics.subagent_error_count}`,
    },
    {
      label: "MCP",
      value: mcpEvents === 1 ? "1 event" : `${mcpEvents} events`,
      detail: mcpIncidents > 0 ? `${mcpIncidents} incident` : undefined,
      detailClassName:
        mcpIncidents > 0 ? "agentops-metric-danger" : undefined,
    },
    { label: "Memory", value: String(memoryEvents) },
    { label: "Status", value: metrics.final_status },
  ];

  return (
    <dl className="agentops-metrics grid min-h-20 grid-cols-2 border-b sm:grid-cols-4 xl:grid-cols-7">
      {cells.map(({ label, value, detail, detailClassName }) => (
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
          {detail ? (
            <p
              className={`mt-0.5 truncate text-[10px] font-medium ${detailClassName ?? "agentops-muted"}`}
            >
              {detail}
            </p>
          ) : null}
        </div>
      ))}
    </dl>
  );
}
