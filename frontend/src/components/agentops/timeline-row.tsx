import {
  Activity,
  Bot,
  BrainCircuit,
  Database,
  Network,
  Shield,
  TerminalSquare,
} from "lucide-react";

import type { TimelineItem } from "@/core/agentops/types";

function PhaseIcon({ phase }: { phase: TimelineItem["phase"] }) {
  const className = "size-3.5";
  switch (phase) {
    case "model":
      return (
        <BrainCircuit className={`${className} text-[#6877b3]`} aria-hidden />
      );
    case "tool":
      return (
        <TerminalSquare className={`${className} text-[#b97a30]`} aria-hidden />
      );
    case "subagent":
      return <Bot className={`${className} text-[#4c93a2]`} aria-hidden />;
    case "middleware":
      return <Shield className={`${className} text-[#9b6788]`} aria-hidden />;
    case "mcp":
      return <Network className={`${className} text-[#3e8b69]`} aria-hidden />;
    case "memory":
      return <Database className={`${className} text-[#5d8b82]`} aria-hidden />;
    default:
      return (
        <Activity
          className={`${className} text-[var(--agentops-faint)]`}
          aria-hidden
        />
      );
  }
}

function statusClass(status: TimelineItem["status"]): string {
  if (status === "error") return "agentops-status-danger";
  if (status === "success") return "agentops-status-success";
  if (status === "running") return "agentops-status-warning";
  return "agentops-status-neutral";
}

export function TimelineRow({
  item,
  depth,
  onSelect,
}: {
  item: TimelineItem;
  depth: number;
  onSelect?: (item: TimelineItem) => void;
}) {
  return (
    <button
      type="button"
      aria-label={`Event ${item.seq}: ${item.event_type}`}
      onClick={() => onSelect?.(item)}
      className="agentops-timeline-row agentops-focus-ring grid min-h-[3.75rem] w-full grid-cols-[2.5rem_minmax(7rem,0.7fr)_minmax(11rem,1.4fr)_5rem] items-center gap-3 border-t px-5 text-left text-xs first:border-t-0"
    >
      <span className="agentops-muted font-mono tabular-nums">#{item.seq}</span>
      <span
        className="flex min-w-0 items-center gap-2"
        style={{ paddingLeft: `${Math.min(depth, 3) * 10}px` }}
      >
        <PhaseIcon phase={item.phase} />
        <span className="truncate capitalize">{item.component}</span>
      </span>
      <span className="min-w-0">
        <span className="block truncate font-mono text-[11px]">
          {item.event_type}
        </span>
        <span className="agentops-muted mt-0.5 block truncate">
          {item.summary}
        </span>
      </span>
      <span className="flex flex-col items-end gap-1">
        <span
          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${statusClass(item.status)}`}
        >
          {item.status}
        </span>
        <span className="agentops-muted min-h-3 font-mono text-[10px] tabular-nums">
          {item.duration_ms === null ? "" : `${item.duration_ms} ms`}
        </span>
      </span>
    </button>
  );
}
