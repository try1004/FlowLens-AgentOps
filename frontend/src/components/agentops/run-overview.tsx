import { CircleAlert, CircleCheck, Clock3, Radio } from "lucide-react";

import type { RunSummary } from "@/core/agentops/types";

function statusClass(status: RunSummary["status"] | undefined): string {
  if (status === "success") return "agentops-status-success";
  if (["error", "timeout", "interrupted"].includes(status ?? "")) {
    return "agentops-status-danger";
  }
  if (status === "running" || status === "pending") {
    return "agentops-status-warning";
  }
  return "agentops-status-neutral";
}

function StatusIcon({ status }: { status: RunSummary["status"] | undefined }) {
  if (status === "success")
    return <CircleCheck className="size-4" aria-hidden />;
  if (["error", "timeout", "interrupted"].includes(status ?? "")) {
    return <CircleAlert className="size-4" aria-hidden />;
  }
  return <Clock3 className="size-4" aria-hidden />;
}

function sourceCopy(mode: "remote" | "replay") {
  return mode === "remote" ? "Live runtime data" : "Replay data source";
}

export function RunOverview({
  run,
  mode,
  incidentCause,
}: {
  run: RunSummary | null;
  mode: "remote" | "replay";
  incidentCause?: string;
}) {
  const hasIncident = run?.status === "success" && Boolean(incidentCause);
  const displayStatus = hasIncident ? "Success with incident" : run?.status;

  return (
    <section
      className="agentops-run-overview px-5 py-4 sm:px-6"
      aria-label="Run context"
    >
      <div className="flex flex-wrap items-start justify-between gap-x-5 gap-y-3">
        <div className="min-w-0">
          <p className="agentops-eyebrow">Run context</p>
          <h2 className="mt-1 truncate font-mono text-sm font-semibold sm:text-base">
            {run?.run_id ?? "No run selected"}
          </h2>
        </div>
        <div
          className="agentops-mode-indicator flex items-center gap-1.5 text-xs font-medium"
          data-mode={mode}
        >
          <Radio className="size-3.5" aria-hidden />
          <span>{sourceCopy(mode)}</span>
        </div>
      </div>

      {run ? (
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs">
          <span className="agentops-muted min-w-0 truncate">
            Thread:{" "}
            <span className="text-foreground font-mono">{run.thread_id}</span>
          </span>
          <span className="agentops-muted min-w-0 truncate">
            Model:{" "}
            <span className="text-foreground">
              {run.model_name ?? "Not reported"}
            </span>
          </span>
          <span
            className={`${hasIncident ? "agentops-status-warning" : statusClass(run.status)} inline-flex items-center gap-1.5 rounded-md px-2 py-1 font-medium`}
          >
            {hasIncident ? <CircleAlert className="size-4" aria-hidden /> : <StatusIcon status={run.status} />}
            {displayStatus}
          </span>
          {hasIncident ? (
            <span className="font-mono text-xs text-[var(--agentops-warning)]">
              {incidentCause}
            </span>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
