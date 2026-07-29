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
    <main className="agentops-shell agentops-canvas h-dvh min-h-[38rem] overflow-hidden p-2 sm:p-3">
      <div className="mx-auto flex h-full min-h-0 w-full max-w-[1720px] flex-col gap-2.5 sm:gap-3">
        <header className="agentops-topbar flex h-[3.75rem] shrink-0 items-center px-4 sm:px-5">
          <div className="flex min-w-0 items-center gap-3">
            <div className="agentops-brand-mark flex size-8 shrink-0 items-center justify-center text-white">
              <ShieldCheck className="size-4" aria-hidden />
            </div>
            <div className="min-w-0">
              <h1 className="truncate text-[15px] font-semibold tracking-normal">
                FlowLens AgentOps
              </h1>
              <p className="agentops-muted truncate text-xs">
                Runtime diagnostics and deterministic failure attribution
              </p>
            </div>
          </div>
          <div
            className="agentops-mode-indicator ml-auto flex items-center gap-1.5 text-xs"
            data-mode={mode}
          >
            <Radio className="size-3.5" aria-hidden />
            <span className="capitalize">{mode}</span>
          </div>
        </header>

        <nav
          className="agentops-panel flex h-12 shrink-0 items-center gap-2 px-3 min-[1100px]:hidden"
          aria-label="Compact AgentOps panels"
        >
          <button
            type="button"
            aria-label="Open run explorer"
            onClick={() => setRunsOpen(true)}
            className="agentops-control flex h-8 shrink-0 items-center gap-2 px-3 text-xs font-medium"
          >
            <ListFilter className="size-3.5" aria-hidden />
            Runs
          </button>
          <div
            role="tablist"
            aria-label="Diagnostic view"
            className="agentops-segmented grid min-w-0 flex-1 grid-cols-3"
          >
            <button
              type="button"
              role="tab"
              aria-selected={compactView === "timeline"}
              onClick={() => setCompactView("timeline")}
              className="agentops-focus-ring flex h-7 min-w-0 items-center justify-center gap-1.5 rounded-md px-2 text-xs font-medium"
            >
              <Rows3 className="size-3.5 shrink-0" aria-hidden />
              <span className="truncate">Timeline</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={compactView === "trace"}
              onClick={() => setCompactView("trace")}
              className="agentops-focus-ring flex h-7 min-w-0 items-center justify-center gap-1.5 rounded-md px-2 text-xs font-medium"
            >
              <Activity className="size-3.5 shrink-0" aria-hidden />
              <span className="truncate">Trace</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={compactView === "cause"}
              onClick={() => setCompactView("cause")}
              className="agentops-focus-ring flex h-7 min-w-0 items-center justify-center gap-1.5 rounded-md px-2 text-xs font-medium"
            >
              <FileSearch className="size-3.5 shrink-0" aria-hidden />
              <span className="truncate">Root cause</span>
            </button>
          </div>
        </nav>

        <div className="agentops-workbench relative grid min-h-0 flex-1 grid-cols-1 gap-2.5 overflow-hidden min-[1100px]:grid-cols-[minmax(15.5rem,17.5rem)_minmax(31rem,1fr)_minmax(18rem,21rem)] min-[1100px]:gap-3">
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
            className={`${compactView === "cause" ? "hidden" : "flex"} agentops-panel min-h-0 min-w-0 flex-col overflow-hidden min-[1100px]:flex`}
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
                  className={`${compactView === "trace" ? "block" : "hidden"} agentops-divider shrink-0 border-b min-[1100px]:block`}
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
                  <div className="agentops-divider flex items-center border-b px-5 py-3.5">
                    <h3 className="text-sm font-semibold">
                      Execution Timeline
                    </h3>
                    <span className="agentops-muted ml-auto text-xs tabular-nums">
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
                className="agentops-panel h-full min-h-72 p-5"
                aria-label="Root Cause"
              >
                <p className="text-sm">
                  Select a run to inspect deterministic attribution.
                </p>
              </aside>
            )}
          </div>
        </div>
      </div>
      <EventDetailSheet
        item={selectedEvent}
        onClose={() => setSelectedEvent(null)}
      />
    </main>
  );
}
