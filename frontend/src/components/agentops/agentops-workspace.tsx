"use client";

import { Radio, ShieldCheck } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { useAgentOpsRuns, useRunDiagnostics } from "@/core/agentops/hooks";
import type { RunSummary } from "@/core/agentops/types";

import { RunExplorer, type RunStatusFilter } from "./run-explorer";
import { ErrorState, LoadingState } from "./states";

export function AgentOpsWorkspace({
  initialRunId,
  mode,
}: {
  initialRunId?: string;
  mode: "remote" | "replay";
}) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<RunStatusFilter>("all");
  const [selected, setSelected] = useState<RunSummary | null>(null);
  const status = statusFilter === "all" ? undefined : statusFilter;
  const runsQuery = useAgentOpsRuns({ status, limit: 50 });
  const runs = useMemo(() => runsQuery.data?.items ?? [], [runsQuery.data]);

  useEffect(() => {
    if (runs.length === 0) {
      setSelected(null);
      return;
    }
    if (selected && runs.some((run) => run.run_id === selected.run_id)) return;
    setSelected(
      runs.find((run) => run.run_id === initialRunId) ?? runs[0] ?? null,
    );
  }, [initialRunId, runs, selected]);

  const diagnosticsQuery = useRunDiagnostics(
    selected?.thread_id,
    selected?.run_id,
    selected?.status,
  );

  return (
    <main className="bg-muted/30 text-foreground flex h-dvh min-h-[38rem] flex-col overflow-hidden">
      <header className="bg-background flex h-14 shrink-0 items-center border-b px-4 sm:px-5">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex size-8 shrink-0 items-center justify-center rounded-md bg-cyan-700 text-white">
            <ShieldCheck className="size-4" aria-hidden />
          </div>
          <div className="min-w-0">
            <h1 className="truncate text-sm font-semibold">FlowLens AgentOps</h1>
            <p className="text-muted-foreground truncate text-xs">
              Runtime diagnostics and deterministic failure attribution
            </p>
          </div>
        </div>
        <div className="text-muted-foreground ml-auto flex items-center gap-1.5 text-xs">
          <Radio
            className={`size-3.5 ${mode === "remote" ? "text-emerald-600" : "text-amber-600"}`}
            aria-hidden
          />
          <span className="capitalize">{mode}</span>
        </div>
      </header>

      <div className="grid min-h-0 flex-1 grid-cols-1 overflow-y-auto min-[1100px]:grid-cols-[minmax(15rem,18rem)_minmax(28rem,1fr)_minmax(18rem,22rem)] min-[1100px]:overflow-hidden">
        <RunExplorer
          runs={runs}
          selectedRunId={selected?.run_id}
          search={search}
          statusFilter={statusFilter}
          isLoading={runsQuery.isLoading}
          error={runsQuery.error}
          onSearchChange={setSearch}
          onStatusFilterChange={setStatusFilter}
          onSelect={setSelected}
        />

        <section className="bg-background min-h-[28rem] min-w-0 border-r" aria-label="Run diagnostics">
          <div className="border-b px-5 py-4">
            <p className="text-muted-foreground text-xs font-medium uppercase">Selected run</p>
            <h2 className="mt-1 truncate font-mono text-sm">
              {selected?.run_id ?? "No run selected"}
            </h2>
          </div>
          {diagnosticsQuery.isLoading ? (
            <LoadingState label="Loading diagnostics" />
          ) : null}
          {diagnosticsQuery.error ? (
            <ErrorState label={diagnosticsQuery.error.message} />
          ) : null}
          {diagnosticsQuery.data ? (
            <div className="p-5">
              <p className="text-muted-foreground text-xs">Primary cause</p>
              <p className="mt-2 font-mono text-xl font-semibold text-cyan-800 dark:text-cyan-200">
                {diagnosticsQuery.data.failure_attribution.primary_cause}
              </p>
            </div>
          ) : null}
        </section>

        <aside className="bg-background min-h-72 p-5" aria-label="Root Cause">
          <p className="text-muted-foreground text-xs font-medium uppercase">Root Cause</p>
          <p className="mt-3 text-sm leading-6">
            Select a run to inspect deterministic attribution and evidence.
          </p>
        </aside>
      </div>
    </main>
  );
}
