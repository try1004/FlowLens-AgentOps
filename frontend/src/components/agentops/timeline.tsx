import type { TimelineItem } from "@/core/agentops/types";

import { EmptyState } from "./states";
import { TimelineRow } from "./timeline-row";

function spanDepth(item: TimelineItem, items: TimelineItem[]): number {
  const bySpan = new Map(
    items
      .filter((candidate) => candidate.span_id)
      .map((candidate) => [candidate.span_id, candidate]),
  );
  let depth = 0;
  let parent = item.parent_span_id;
  const visited = new Set<string>();
  while (parent && depth < 3 && !visited.has(parent)) {
    visited.add(parent);
    depth += 1;
    parent = bySpan.get(parent)?.parent_span_id ?? null;
  }
  return depth;
}

export function Timeline({
  items,
  onSelect,
}: {
  items: TimelineItem[];
  onSelect?: (item: TimelineItem) => void;
}) {
  if (items.length === 0) return <EmptyState label="No events in this phase" />;
  return (
    <div className="min-w-[34rem]" aria-label="Execution Timeline events">
      {items.map((item) => (
        <TimelineRow
          key={item.seq}
          item={item}
          depth={spanDepth(item, items)}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}
