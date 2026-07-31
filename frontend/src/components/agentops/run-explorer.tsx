import {
  Activity,
  CheckCircle2,
  Clock3,
  Search,
  X,
  XCircle,
} from "lucide-react";

import type { RunSummary } from "@/core/agentops/types";

import { EmptyState, ErrorState, LoadingState } from "./states";

export type RunStatusFilter = "all" | "running" | "error";

function runLabel(runId: string): string {
  return runId
    .split("-")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function hasIncident(run: RunSummary): boolean {
  return Boolean(run.diagnostic_category && run.diagnostic_category !== "NONE");
}

function isFailed(run: RunSummary): boolean {
  return hasIncident(run) || ["error", "timeout", "interrupted"].includes(run.status);
}

function statusLabel(run: RunSummary): string {
  if (hasIncident(run)) {
    return `success with incident: ${run.diagnostic_category}`;
  }
  return run.status;
}

function StatusIcon({ run }: { run: RunSummary }) {
  if (hasIncident(run)) {
    return (
      <XCircle className="size-3.5 text-[var(--agentops-danger)]" aria-hidden />
    );
  }
  const { status } = run;
  if (status === "success") {
    return (
      <CheckCircle2
        className="size-3.5 text-[var(--agentops-success)]"
        aria-hidden
      />
    );
  }
  if (["error", "timeout", "interrupted"].includes(status)) {
    return (
      <XCircle className="size-3.5 text-[var(--agentops-danger)]" aria-hidden />
    );
  }
  return (
    <Clock3 className="size-3.5 text-[var(--agentops-warning)]" aria-hidden />
  );
}

export function RunExplorer({
  runs,
  selectedRunId,
  search,
  statusFilter,
  isLoading,
  error,
  onSearchChange,
  onStatusFilterChange,
  onClose,
  onSelect,
}: {
  runs: RunSummary[];
  selectedRunId?: string;
  search: string;
  statusFilter: RunStatusFilter;
  isLoading: boolean;
  error: Error | null;
  onSearchChange: (value: string) => void;
  onStatusFilterChange: (value: RunStatusFilter) => void;
  onClose?: () => void;
  onSelect: (run: RunSummary) => void;
}) {
  const normalizedSearch = search.trim().toLocaleLowerCase();
  const visibleRuns = runs.filter((run) => {
    if (statusFilter === "running" && run.status !== "running") return false;
    if (statusFilter === "error" && !isFailed(run)) return false;
    if (!normalizedSearch) return true;
    return `${run.run_id} ${run.thread_id} ${run.model_name ?? ""}`
      .toLocaleLowerCase()
      .includes(normalizedSearch);
  });

  return (
    <aside
      className="agentops-panel flex h-full min-h-0 flex-col overflow-hidden"
      aria-label="Run Explorer"
    >
      <div className="agentops-divider border-b px-4 py-4">
        <div className="mb-3 flex items-center gap-2">
          <Activity
            className="size-4 text-[var(--agentops-accent)]"
            aria-hidden
          />
          <h2 className="text-sm font-semibold">Run Explorer</h2>
          <span className="agentops-muted ml-auto text-xs tabular-nums">
            {runs.length}
          </span>
          {onClose ? (
            <button
              type="button"
              aria-label="Close run explorer"
              title="Close run explorer"
              onClick={onClose}
              className="agentops-control flex size-7 items-center justify-center min-[1100px]:hidden"
            >
              <X className="size-4" aria-hidden />
            </button>
          ) : null}
        </div>

        <label className="relative block">
          <Search
            className="agentops-muted pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2"
            aria-hidden
          />
          <span className="sr-only">Search runs</span>
          <input
            value={search}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search runs"
            className="agentops-control h-9 w-full pr-3 pl-9 text-sm outline-none"
          />
        </label>

        <div
          className="agentops-segmented mt-3 grid grid-cols-3"
          aria-label="Run status"
        >
          {(["all", "running", "error"] as const).map((value) => (
            <button
              key={value}
              type="button"
              aria-pressed={statusFilter === value}
              onClick={() => onStatusFilterChange(value)}
              className="agentops-focus-ring h-7 rounded-md px-2 text-xs font-medium capitalize"
            >
              {value === "error" ? "Failed" : value}
            </button>
          ))}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        {isLoading ? <LoadingState label="Loading runs" /> : null}
        {error ? <ErrorState label={error.message} /> : null}
        {!isLoading && !error && visibleRuns.length === 0 ? (
          <EmptyState label="No runs match this view" />
        ) : null}
        <div className="space-y-1">
          {visibleRuns.map((run) => {
            const selected = run.run_id === selectedRunId;
            return (
              <button
                key={run.run_id}
                type="button"
                aria-label={`${runLabel(run.run_id)}, ${statusLabel(run)}`}
                aria-pressed={selected}
                onClick={() => onSelect(run)}
                className="agentops-run-item agentops-focus-ring flex min-h-20 w-full flex-col justify-center px-3 py-2.5 text-left"
              >
                <span className="flex w-full min-w-0 items-center gap-2">
                  <StatusIcon run={run} />
                  <span className="truncate text-sm font-medium">
                    {runLabel(run.run_id)}
                  </span>
                  <span className="agentops-muted ml-auto text-[11px] tabular-nums">
                    {run.total_tokens.toLocaleString()} tok
                  </span>
                </span>
                <span className="agentops-muted mt-1 block w-full truncate font-mono text-[11px]">
                  {run.run_id}
                </span>
                <span className="agentops-muted mt-1 text-[11px]">
                  {hasIncident(run) ? (
                    <span className="font-medium text-[var(--agentops-danger)]">
                      {run.diagnostic_category}
                    </span>
                  ) : (
                    <>Updated {new Date(run.updated_at).toLocaleTimeString()}</>
                  )}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </aside>
  );
}
