"use client";

import {
  Activity,
  FileSearch,
  ListFilter,
  Radio,
  Rows3,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import {
  useAgentOpsRuns,
  useRunDiagnostics,
  useRunTimeline,
} from "@/core/agentops/hooks";
import type { RunSummary } from "@/core/agentops/types";
import type { TimelineItem } from "@/core/agentops/types";

import { DiagnosticsPanel } from "./diagnostics-panel";
import { EventDetailSheet } from "./event-detail-sheet";
import { MetricsStrip } from "./metrics-strip";
import { PhaseFilter, type PhaseFilterValue } from "./phase-filter";
import { RunExplorer, type RunStatusFilter } from "./run-explorer";
import { RunOverview } from "./run-overview";
import { ErrorState, LoadingState } from "./states";
import { Timeline } from "./timeline";
import { TraceWaterfall } from "./trace-waterfall";

export function AgentOpsWorkspace({
  initialRunId,
  mode,
}: {
  initialRunId?: string;
  mode: "remote" | "replay";
}) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<RunStatusFilter>("all");
  const [phaseFilter, setPhaseFilter] = useState<PhaseFilterValue>("all");
  const [selected, setSelected] = useState<RunSummary | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<TimelineItem | null>(null);
  const [compactView, setCompactView] = useState<
    "timeline" | "trace" | "cause"
  >("timeline");
  const [runsOpen, setRunsOpen] = useState(false);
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
  const timelineQuery = useRunTimeline(
    selected?.thread_id,
    selected?.run_id,
    { phases: phaseFilter === "all" ? undefined : [phaseFilter], limit: 200 },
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
            <h1 className="truncate text-sm font-semibold">
              FlowLens AgentOps
            </h1>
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

      <nav
        className="bg-background flex h-12 shrink-0 items-center gap-2 border-b px-3 min-[1100px]:hidden"
        aria-label="Compact AgentOps panels"
      >
        <button
          type="button"
          aria-label="Open run explorer"
          onClick={() => setRunsOpen(true)}
          className="hover:bg-muted flex h-8 shrink-0 items-center gap-2 rounded-md border px-3 text-xs font-medium"
        >
          <ListFilter className="size-3.5" aria-hidden />
          Runs
        </button>
        <div
          role="tablist"
          aria-label="Diagnostic view"
          className="bg-muted grid min-w-0 flex-1 grid-cols-3 rounded-md p-0.5"
        >
          <button
            type="button"
            role="tab"
            aria-selected={compactView === "timeline"}
            onClick={() => setCompactView("timeline")}
            className="aria-selected:bg-background flex h-7 min-w-0 items-center justify-center gap-1.5 rounded-sm px-2 text-xs font-medium aria-selected:shadow-sm"
          >
            <Rows3 className="size-3.5 shrink-0" aria-hidden />
            <span className="truncate">Timeline</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={compactView === "trace"}
            onClick={() => setCompactView("trace")}
            className="aria-selected:bg-background flex h-7 min-w-0 items-center justify-center gap-1.5 rounded-sm px-2 text-xs font-medium aria-selected:shadow-sm"
          >
            <Activity className="size-3.5 shrink-0" aria-hidden />
            <span className="truncate">Trace</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={compactView === "cause"}
            onClick={() => setCompactView("cause")}
            className="aria-selected:bg-background flex h-7 min-w-0 items-center justify-center gap-1.5 rounded-sm px-2 text-xs font-medium aria-selected:shadow-sm"
          >
            <FileSearch className="size-3.5 shrink-0" aria-hidden />
            <span className="truncate">Root cause</span>
          </button>
        </div>
      </nav>

      <div className="relative grid min-h-0 flex-1 grid-cols-1 overflow-hidden min-[1100px]:grid-cols-[minmax(15rem,18rem)_minmax(28rem,1fr)_minmax(18rem,22rem)]">
        {runsOpen ? (
          <button
            type="button"
            aria-label="Dismiss run explorer"
            onClick={() => setRunsOpen(false)}
            className="fixed inset-0 z-30 bg-black/20 min-[1100px]:hidden"
          />
        ) : null}
        <div
          role={runsOpen ? "dialog" : undefined}
          aria-modal={runsOpen ? true : undefined}
          aria-label={runsOpen ? "Run Explorer drawer" : undefined}
          className={`${runsOpen ? "fixed inset-y-0 left-0 z-40 block w-[calc(100vw-2rem)] max-w-sm shadow-xl" : "hidden"} min-[1100px]:static min-[1100px]:z-auto min-[1100px]:block min-[1100px]:w-auto min-[1100px]:max-w-none min-[1100px]:shadow-none`}
        >
          <RunExplorer
            runs={runs}
            selectedRunId={selected?.run_id}
            search={search}
            statusFilter={statusFilter}
            isLoading={runsQuery.isLoading}
            error={runsQuery.error}
            onSearchChange={setSearch}
            onStatusFilterChange={setStatusFilter}
            onClose={() => setRunsOpen(false)}
            onSelect={(run) => {
              setSelected(run);
              setRunsOpen(false);
            }}
          />
        </div>

        <section
          className={`${compactView === "cause" ? "hidden" : "flex"} bg-background min-h-0 min-w-0 flex-col border-r min-[1100px]:flex`}
          aria-label="Run diagnostics"
        >
          <RunOverview run={selected} mode={mode} />
          {diagnosticsQuery.isLoading || timelineQuery.isLoading ? (
            <LoadingState label="Loading diagnostics" />
          ) : null}
          {diagnosticsQuery.error ? (
            <ErrorState label={diagnosticsQuery.error.message} />
          ) : null}
          {timelineQuery.error ? (
            <ErrorState label={timelineQuery.error.message} />
          ) : null}
          {diagnosticsQuery.data && timelineQuery.data ? (
            <>
              <MetricsStrip
                metrics={diagnosticsQuery.data.metrics}
                timeline={diagnosticsQuery.data.timeline}
              />
              <div
                className={`${compactView === "trace" ? "block" : "hidden"} shrink-0 border-b min-[1100px]:block`}
              >
                <div className="overflow-x-auto">
                  <TraceWaterfall
                    items={timelineQuery.data.items}
                    selectedSeq={selectedEvent?.seq}
                    onSelect={setSelectedEvent}
                  />
                </div>
              </div>
              <div
                className={`${compactView === "timeline" ? "flex" : "hidden"} min-h-0 flex-1 flex-col min-[1100px]:flex`}
              >
                <div className="flex items-center border-b px-4 py-3">
                  <h3 className="text-sm font-semibold">Execution Timeline</h3>
                  <span className="text-muted-foreground ml-auto text-xs tabular-nums">
                    {timelineQuery.data.items.length} events
                  </span>
                </div>
                <PhaseFilter value={phaseFilter} onChange={setPhaseFilter} />
                <div className="min-h-0 flex-1 overflow-auto">
                  <Timeline
                    items={timelineQuery.data.items}
                    onSelect={setSelectedEvent}
                  />
                </div>
              </div>
            </>
          ) : null}
        </section>

        <div
          className={`${compactView === "cause" ? "block" : "hidden"} min-h-0 min-[1100px]:block`}
        >
          {diagnosticsQuery.data && selected ? (
            <DiagnosticsPanel
              failure={diagnosticsQuery.data.failure_attribution}
              threadId={selected.thread_id}
              runId={selected.run_id}
              onEvidenceSelect={(seq) => {
                setSelectedEvent(
                  diagnosticsQuery.data.timeline.find(
                    (item) => item.seq === seq,
                  ) ?? null,
                );
              }}
            />
          ) : (
            <aside
              className="bg-background h-full min-h-72 p-5"
              aria-label="Root Cause"
            >
              <p className="text-sm">
                Select a run to inspect deterministic attribution.
              </p>
            </aside>
          )}
        </div>
      </div>
      <EventDetailSheet
        item={selectedEvent}
        onClose={() => setSelectedEvent(null)}
      />
    </main>
  );
}
