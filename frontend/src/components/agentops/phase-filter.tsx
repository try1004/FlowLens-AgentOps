import type { TimelinePhase } from "@/core/agentops/types";

export type PhaseFilterValue = "all" | TimelinePhase;

const FILTERS: Array<{ label: string; value: PhaseFilterValue }> = [
  { label: "All", value: "all" },
  { label: "Model", value: "model" },
  { label: "Tool", value: "tool" },
  { label: "Subagent", value: "subagent" },
  { label: "Middleware", value: "middleware" },
  { label: "MCP", value: "mcp" },
  { label: "Memory", value: "memory" },
  { label: "Runtime", value: "runtime" },
];

export function PhaseFilter({
  value,
  onChange,
}: {
  value: PhaseFilterValue;
  onChange: (value: PhaseFilterValue) => void;
}) {
  return (
    <div className="overflow-x-auto px-4 py-3" aria-label="Timeline phase">
      <div className="bg-muted flex w-max min-w-full rounded-md p-0.5">
        {FILTERS.map((filter) => (
          <button
            key={filter.value}
            type="button"
            aria-pressed={value === filter.value}
            onClick={() => onChange(filter.value)}
            className="aria-pressed:bg-background h-7 shrink-0 rounded-sm px-3 text-xs font-medium aria-pressed:shadow-sm"
          >
            {filter.label}
          </button>
        ))}
      </div>
    </div>
  );
}
