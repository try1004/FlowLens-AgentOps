import type { TimelineItem } from "@/core/agentops/types";

import { EmptyState } from "./states";

const MIN_BAR_WIDTH_PERCENT = 2;

export type TraceRow = {
  item: TimelineItem;
  depth: number;
  offsetPercent: number;
  widthPercent: number;
};

function spanDepth(item: TimelineItem, items: TimelineItem[]): number {
  const bySpan = new Map(
    items
      .filter((candidate) => candidate.span_id)
      .map((candidate) => [candidate.span_id, candidate]),
  );
  const visited = new Set<string>();
  let depth = 0;
  let parent = item.parent_span_id;

  while (parent && depth < 3 && !visited.has(parent)) {
    visited.add(parent);
    depth += 1;
    parent = bySpan.get(parent)?.parent_span_id ?? null;
  }

  return depth;
}

function hasTraceTiming(items: TimelineItem[]): boolean {
  return (
    items.length > 0 &&
    items.every(
      (item) =>
        Number.isFinite(Date.parse(item.timestamp)) &&
        item.duration_ms !== null,
    )
  );
}

export function buildTraceRows(items: TimelineItem[]): TraceRow[] {
  if (!hasTraceTiming(items)) return [];

  const startTimes = items.map((item) => Date.parse(item.timestamp));
  const traceStart = Math.min(...startTimes);
  const traceEnd = Math.max(
    ...items.map(
      (item) => Date.parse(item.timestamp) + (item.duration_ms ?? 0),
    ),
  );
  const traceWindow = Math.max(traceEnd - traceStart, 1);

  return items.map((item) => {
    const itemStart = Date.parse(item.timestamp);
    const rawWidth = ((item.duration_ms ?? 0) / traceWindow) * 100;
    const widthPercent = Math.min(
      100,
      Math.max(MIN_BAR_WIDTH_PERCENT, rawWidth),
    );
    const rawOffset = ((itemStart - traceStart) / traceWindow) * 100;
    const offsetPercent = Math.min(
      100 - widthPercent,
      Math.max(0, rawOffset),
    );

    return {
      item,
      depth: spanDepth(item, items),
      offsetPercent,
      widthPercent,
    };
  });
}

function durationLabel(durationMs: number): string {
  if (durationMs < 1000) return `${durationMs} ms`;
  return `${(durationMs / 1000).toFixed(durationMs < 10000 ? 2 : 1)} s`;
}

function TraceFallback({
  items,
  selectedSeq,
  onSelect,
}: {
  items: TimelineItem[];
  selectedSeq?: number;
  onSelect?: (item: TimelineItem) => void;
}) {
  return (
    <div className="agentops-trace-fallback">
      <p className="text-muted-foreground text-xs">
        Trace timing is unavailable
      </p>
      <div className="mt-3 space-y-1">
        {items.map((item) => (
          <button
            key={item.seq}
            type="button"
            aria-label={`Trace event ${item.seq}: ${item.event_type}`}
            aria-pressed={selectedSeq === item.seq}
            onClick={() => onSelect?.(item)}
            className="agentops-control agentops-focus-ring flex min-h-9 w-full items-center gap-3 px-3 text-left text-xs aria-pressed:border-[var(--agentops-accent)] aria-pressed:bg-[var(--agentops-accent-soft)]"
          >
            <span className="text-muted-foreground font-mono tabular-nums">
              #{item.seq}
            </span>
            <span className="min-w-0 truncate font-mono text-[11px]">
              {item.event_type}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

export function TraceWaterfall({
  items,
  selectedSeq,
  onSelect,
}: {
  items: TimelineItem[];
  selectedSeq?: number;
  onSelect?: (item: TimelineItem) => void;
}) {
  if (items.length === 0) {
    return <EmptyState label="No trace events in this phase" />;
  }

  const rows = buildTraceRows(items);
  const traceDuration = rows.length
    ? Math.max(
        ...rows.map(
          ({ item }) =>
            Date.parse(item.timestamp) + (item.duration_ms ?? 0),
        ),
      ) - Math.min(...rows.map(({ item }) => Date.parse(item.timestamp)))
    : 0;

  return (
    <section className="agentops-trace" aria-label="Execution trace">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="agentops-eyebrow">Execution trace</p>
          <h3 className="mt-1 text-sm font-semibold">Trace Waterfall</h3>
        </div>
        <span className="text-muted-foreground text-xs tabular-nums">
          {rows.length ? durationLabel(traceDuration) : `${items.length} events`}
        </span>
      </div>

      {rows.length === 0 ? (
        <TraceFallback
          items={items}
          selectedSeq={selectedSeq}
          onSelect={onSelect}
        />
      ) : (
        <div className="mt-4 min-w-[34rem]">
          <div className="agentops-trace-scale ml-[8.75rem]">
            <span>0 ms</span>
            <span>{durationLabel(traceDuration)}</span>
          </div>
          <div className="mt-2 space-y-1">
            {rows.map((row) => (
              <button
                key={row.item.seq}
                type="button"
                aria-label={`Trace event ${row.item.seq}: ${row.item.event_type}`}
                aria-pressed={selectedSeq === row.item.seq}
                onClick={() => onSelect?.(row.item)}
                className="agentops-trace-row agentops-focus-ring"
              >
                <span
                  className="min-w-0 truncate"
                  style={{ paddingLeft: `${row.depth * 10}px` }}
                >
                  <span className="block truncate text-xs font-medium capitalize">
                    {row.item.component}
                  </span>
                  <span className="text-muted-foreground block truncate font-mono text-[10px]">
                    {row.item.event_type}
                  </span>
                </span>
                <span className="agentops-trace-track" aria-hidden>
                  <span
                    className={`agentops-trace-bar agentops-trace-bar-${row.item.phase} agentops-trace-bar-${row.item.status}`}
                    style={{
                      left: `${row.offsetPercent}%`,
                      width: `${row.widthPercent}%`,
                    }}
                  />
                </span>
                <span className="text-muted-foreground text-right font-mono text-[10px] tabular-nums">
                  {durationLabel(row.item.duration_ms ?? 0)}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
