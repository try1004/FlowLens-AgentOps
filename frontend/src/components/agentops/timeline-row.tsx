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
        <BrainCircuit className={`${className} text-blue-600`} aria-hidden />
      );
    case "tool":
      return (
        <TerminalSquare className={`${className} text-amber-600`} aria-hidden />
      );
    case "subagent":
      return <Bot className={`${className} text-cyan-700`} aria-hidden />;
    case "middleware":
      return <Shield className={`${className} text-rose-600`} aria-hidden />;
    case "mcp":
      return (
        <Network className={`${className} text-emerald-600`} aria-hidden />
      );
    case "memory":
      return <Database className={`${className} text-teal-600`} aria-hidden />;
    default:
      return <Activity className={`${className} text-zinc-500`} aria-hidden />;
  }
}

function statusClass(status: TimelineItem["status"]): string {
  if (status === "error")
    return "bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300";
  if (status === "success")
    return "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300";
  if (status === "running")
    return "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300";
  return "bg-muted text-muted-foreground";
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
      className="hover:bg-muted/60 grid min-h-14 w-full grid-cols-[2.5rem_minmax(7rem,0.7fr)_minmax(11rem,1.4fr)_5rem] items-center gap-3 border-t px-4 text-left text-xs first:border-t-0"
    >
      <span className="text-muted-foreground font-mono tabular-nums">
        #{item.seq}
      </span>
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
        <span className="text-muted-foreground mt-0.5 block truncate">
          {item.summary}
        </span>
      </span>
      <span className="flex flex-col items-end gap-1">
        <span
          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${statusClass(item.status)}`}
        >
          {item.status}
        </span>
        <span className="text-muted-foreground min-h-3 font-mono text-[10px] tabular-nums">
          {item.duration_ms === null ? "" : `${item.duration_ms} ms`}
        </span>
      </span>
    </button>
  );
}
