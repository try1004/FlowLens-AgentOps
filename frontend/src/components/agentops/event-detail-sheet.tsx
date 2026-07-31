import { ChevronDown, X } from "lucide-react";
import { useEffect, useState } from "react";

import type { TimelineItem } from "@/core/agentops/types";

function metadataValue(value: unknown): string {
  if (typeof value === "string") return value;
  if (value === null) return "null";
  return JSON.stringify(value);
}

function metadataString(
  metadata: TimelineItem["metadata"],
  keys: string[],
): string | null {
  for (const key of keys) {
    const value = metadata[key];
    if (typeof value === "string" && value.trim()) return value;
  }
  return null;
}

export function EventDetailSheet({
  item,
  onClose,
}: {
  item: TimelineItem | null;
  onClose: () => void;
}) {
  const [metadataOpen, setMetadataOpen] = useState(false);

  useEffect(() => {
    setMetadataOpen(false);
  }, [item?.seq]);

  if (!item) return null;
  const isMcp = item.phase === "mcp";
  const mcpServer = isMcp
    ? (metadataString(item.metadata, ["server_name", "server", "mcp_server"]) ??
      "Not reported")
    : null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/25"
      onMouseDown={onClose}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={`Event ${item.seq} details`}
        className="agentops-sheet h-full w-full max-w-md overflow-y-auto border-l"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="agentops-divider flex h-[3.75rem] items-center border-b px-5">
          <div className="min-w-0">
            <p className="agentops-eyebrow">Event #{item.seq}</p>
            <h2 className="truncate font-mono text-sm">{item.event_type}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close event details"
            title="Close event details"
            className="agentops-control ml-auto flex size-8 items-center justify-center"
          >
            <X className="size-4" aria-hidden />
          </button>
        </header>

        <div className="space-y-6 p-5 text-sm sm:p-6">
          <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-3">
            <dt className="agentops-muted">Phase</dt>
            <dd className="capitalize">{item.phase}</dd>
            <dt className="agentops-muted">
              {isMcp ? "MCP tool" : "Component"}
            </dt>
            <dd className="break-words">{item.component}</dd>
            <dt className="agentops-muted">Status</dt>
            <dd className="capitalize">{item.status}</dd>
            <dt className="agentops-muted">Duration</dt>
            <dd className="tabular-nums">
              {item.duration_ms === null ? "--" : `${item.duration_ms} ms`}
            </dd>
            <dt className="agentops-muted">Span</dt>
            <dd className="font-mono text-xs break-all">
              {item.span_id ?? "--"}
            </dd>
            <dt className="agentops-muted">Parent span</dt>
            <dd className="font-mono text-xs break-all">
              {item.parent_span_id ?? "--"}
            </dd>
          </dl>

          {isMcp ? (
            <div className="agentops-divider border-y py-4">
              <h3 className="agentops-eyebrow">MCP context</h3>
              <dl className="mt-3 grid grid-cols-[7rem_1fr] gap-x-3 gap-y-3">
                <dt className="agentops-muted">Server</dt>
                <dd className="font-mono text-xs break-all">{mcpServer}</dd>
                <dt className="agentops-muted">Tool lifecycle</dt>
                <dd className="font-mono text-xs break-all">
                  {item.event_type}
                </dd>
              </dl>
            </div>
          ) : null}

          <div>
            <h3 className="agentops-eyebrow">Summary</h3>
            <p className="mt-2 leading-6">{item.summary}</p>
          </div>

          <div>
            <button
              type="button"
              aria-expanded={metadataOpen}
              aria-controls={`safe-metadata-${item.seq}`}
              onClick={() => setMetadataOpen((open) => !open)}
              className="agentops-focus-ring flex w-full items-center gap-2 text-left"
            >
              <span className="agentops-eyebrow">Safe metadata</span>
              <span className="agentops-muted text-xs">
                {Object.keys(item.metadata).length} fields
              </span>
              <ChevronDown
                className={`agentops-muted ml-auto size-3.5 transition-transform ${
                  metadataOpen ? "rotate-180" : ""
                }`}
                aria-hidden
              />
            </button>
            {metadataOpen ? (
              <dl
                id={`safe-metadata-${item.seq}`}
                className="agentops-divider mt-2 divide-y border-y"
              >
                {Object.entries(item.metadata).map(([key, value]) => (
                  <div
                    key={key}
                    className="grid grid-cols-[8rem_1fr] gap-3 py-2.5"
                  >
                    <dt className="agentops-muted font-mono text-xs break-all">
                      {key}
                    </dt>
                    <dd className="font-mono text-xs break-all">
                      {metadataValue(value)}
                    </dd>
                  </div>
                ))}
              </dl>
            ) : null}
          </div>
        </div>
      </section>
    </div>
  );
}
