import { X } from "lucide-react";

import type { TimelineItem } from "@/core/agentops/types";

function metadataValue(value: unknown): string {
  if (typeof value === "string") return value;
  if (value === null) return "null";
  return JSON.stringify(value);
}

export function EventDetailSheet({
  item,
  onClose,
}: {
  item: TimelineItem | null;
  onClose: () => void;
}) {
  if (!item) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/20"
      onMouseDown={onClose}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={`Event ${item.seq} details`}
        className="bg-background h-full w-full max-w-md overflow-y-auto border-l shadow-xl"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="flex h-14 items-center border-b px-4">
          <div className="min-w-0">
            <p className="text-muted-foreground text-[11px] font-medium uppercase">
              Event #{item.seq}
            </p>
            <h2 className="truncate font-mono text-sm">{item.event_type}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close event details"
            title="Close event details"
            className="hover:bg-muted ml-auto flex size-8 items-center justify-center rounded-md"
          >
            <X className="size-4" aria-hidden />
          </button>
        </header>

        <div className="space-y-6 p-5 text-sm">
          <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-3">
            <dt className="text-muted-foreground">Phase</dt>
            <dd className="capitalize">{item.phase}</dd>
            <dt className="text-muted-foreground">Component</dt>
            <dd className="break-words">{item.component}</dd>
            <dt className="text-muted-foreground">Status</dt>
            <dd className="capitalize">{item.status}</dd>
            <dt className="text-muted-foreground">Duration</dt>
            <dd className="tabular-nums">
              {item.duration_ms === null ? "--" : `${item.duration_ms} ms`}
            </dd>
            <dt className="text-muted-foreground">Span</dt>
            <dd className="font-mono text-xs break-all">
              {item.span_id ?? "--"}
            </dd>
            <dt className="text-muted-foreground">Parent span</dt>
            <dd className="font-mono text-xs break-all">
              {item.parent_span_id ?? "--"}
            </dd>
          </dl>

          <div>
            <h3 className="text-muted-foreground text-[11px] font-medium uppercase">
              Summary
            </h3>
            <p className="mt-2 leading-6">{item.summary}</p>
          </div>

          <div>
            <h3 className="text-muted-foreground text-[11px] font-medium uppercase">
              Safe metadata
            </h3>
            <dl className="mt-2 divide-y border-y">
              {Object.entries(item.metadata).map(([key, value]) => (
                <div
                  key={key}
                  className="grid grid-cols-[8rem_1fr] gap-3 py-2.5"
                >
                  <dt className="text-muted-foreground font-mono text-xs break-all">
                    {key}
                  </dt>
                  <dd className="font-mono text-xs break-all">
                    {metadataValue(value)}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </section>
    </div>
  );
}
