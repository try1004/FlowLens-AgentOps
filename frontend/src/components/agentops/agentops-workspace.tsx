"use client";

import {
  Activity,
  FileSearch,
  ListFilter,
  Maximize2,
  Minimize2,
  Radio,
  RotateCcw,
  Rows3,
  ShieldCheck,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { GroupImperativeHandle, Layout } from "react-resizable-panels";

import {
  useAgentOpsRuns,
  useRunDiagnostics,
  useRunTimeline,
} from "@/core/agentops/hooks";
import type { RunSummary } from "@/core/agentops/types";
import type { TimelineItem } from "@/core/agentops/types";

import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "../ui/resizable";

import { DiagnosticsPanel } from "./diagnostics-panel";
import { EventDetailSheet } from "./event-detail-sheet";
import { MetricsStrip } from "./metrics-strip";
import { PhaseFilter, type PhaseFilterValue } from "./phase-filter";
import { RunExplorer, type RunStatusFilter } from "./run-explorer";
import { RunOverview } from "./run-overview";
import { ErrorState, LoadingState } from "./states";
import { Timeline } from "./timeline";
import { TraceWaterfall } from "./trace-waterfall";

type FocusPanel = "trace" | "timeline" | "cause" | null;

type WorkbenchLayouts = {
  horizontal: Layout;
  vertical: Layout;
};

const LAYOUT_STORAGE_KEY = "flowlens.agentops.workbench-layout.v1";
const DEFAULT_LAYOUTS: WorkbenchLayouts = {
  horizontal: { runs: 20, diagnostics: 55, cause: 25 },
  vertical: { trace: 43, timeline: 57 },
};

function isValidLayout(layout: unknown, keys: string[]): layout is Layout {
  if (!layout || typeof layout !== "object") return false;
  const record = layout as Record<string, unknown>;
  return keys.every(
    (key) =>
      typeof record[key] === "number" &&
      Number.isFinite(record[key]) &&
      record[key] > 0,
  );
}

function readSavedLayouts(): WorkbenchLayouts {
  try {
    const saved = JSON.parse(
      localStorage.getItem(LAYOUT_STORAGE_KEY) ?? "null",
    );
    if (
      isValidLayout(saved?.horizontal, ["runs", "diagnostics", "cause"]) &&
      isValidLayout(saved?.vertical, ["trace", "timeline"])
    ) {
      return { horizontal: saved.horizontal, vertical: saved.vertical };
    }
  } catch {
    // A stale browser preference should never block diagnostics rendering.
  }
  return DEFAULT_LAYOUTS;
}

function useDesktopWorkbench() {
  // Keep the initial client render aligned with SSR, then enhance to the
  // desktop workbench once the viewport is available.
  const [isDesktop, setIsDesktop] = useState(false);

  useEffect(() => {
    const updateViewport = () => setIsDesktop(window.innerWidth >= 1100);
    updateViewport();
    window.addEventListener("resize", updateViewport);
    return () => window.removeEventListener("resize", updateViewport);
  }, []);

  return isDesktop;
}

function FocusButton({
  panel,
  active,
  onClick,
}: {
  panel: Exclude<FocusPanel, null>;
  active: boolean;
  onClick: () => void;
}) {
  const labels = {
    trace: "Focus trace panel",
    timeline: "Focus timeline panel",
    cause: "Focus root cause panel",
  };
  const label = labels[panel];

  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active}
      title={label}
      onClick={onClick}
      className="agentops-icon-control agentops-focus-ring hidden size-7 items-center justify-center min-[1100px]:inline-flex"
    >
      {active ? (
        <Minimize2 className="size-3.5" aria-hidden />
      ) : (
        <Maximize2 className="size-3.5" aria-hidden />
      )}
    </button>
  );
}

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
  const [focusedPanel, setFocusedPanel] = useState<FocusPanel>(null);
  const isDesktopWorkbench = useDesktopWorkbench();
  const horizontalGroupRef = useRef<GroupImperativeHandle>(null);
  const verticalGroupRef = useRef<GroupImperativeHandle>(null);
  const focusedPanelRef = useRef<FocusPanel>(null);
  const savedLayoutsRef = useRef<WorkbenchLayouts>(DEFAULT_LAYOUTS);
  const runsQuery = useAgentOpsRuns({ limit: 50 });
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

  useEffect(() => {
    const saved = readSavedLayouts();
    savedLayoutsRef.current = saved;
    requestAnimationFrame(() => {
      horizontalGroupRef.current?.setLayout(saved.horizontal);
      verticalGroupRef.current?.setLayout(saved.vertical);
    });
  }, []);

  const saveLayout = useCallback(
    (axis: keyof WorkbenchLayouts, layout: Layout) => {
      if (focusedPanelRef.current) return;
      const next = { ...savedLayoutsRef.current, [axis]: layout };
      savedLayoutsRef.current = next;
      try {
        localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Layout persistence is a convenience, not a requirement for analysis.
      }
    },
    [],
  );

  const applyFocus = useCallback((panel: FocusPanel) => {
    focusedPanelRef.current = panel;
    setFocusedPanel(panel);

    requestAnimationFrame(() => {
      if (!panel) {
        horizontalGroupRef.current?.setLayout(
          savedLayoutsRef.current.horizontal,
        );
        verticalGroupRef.current?.setLayout(savedLayoutsRef.current.vertical);
        return;
      }

      const horizontal =
        panel === "cause"
          ? { runs: 17, diagnostics: 47, cause: 36 }
          : { runs: 16, diagnostics: 66, cause: 18 };
      const vertical =
        panel === "trace"
          ? { trace: 74, timeline: 26 }
          : panel === "timeline"
            ? { trace: 26, timeline: 74 }
            : savedLayoutsRef.current.vertical;

      horizontalGroupRef.current?.setLayout(horizontal);
      verticalGroupRef.current?.setLayout(vertical);
    });
  }, []);

  const toggleFocus = useCallback(
    (panel: Exclude<FocusPanel, null>) => {
      applyFocus(focusedPanelRef.current === panel ? null : panel);
    },
    [applyFocus],
  );

  const resetLayout = useCallback(() => {
    savedLayoutsRef.current = DEFAULT_LAYOUTS;
    focusedPanelRef.current = null;
    setFocusedPanel(null);
    try {
      localStorage.removeItem(LAYOUT_STORAGE_KEY);
    } catch {
      // Ignore browser storage restrictions and still restore the current view.
    }
    requestAnimationFrame(() => {
      horizontalGroupRef.current?.setLayout(DEFAULT_LAYOUTS.horizontal);
      verticalGroupRef.current?.setLayout(DEFAULT_LAYOUTS.vertical);
    });
  }, []);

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
          <button
            type="button"
            aria-label="Reset workbench layout"
            title="Reset workbench layout"
            onClick={resetLayout}
            className="agentops-icon-control agentops-focus-ring ml-3 hidden size-7 items-center justify-center min-[1100px]:inline-flex"
          >
            <RotateCcw className="size-3.5" aria-hidden />
          </button>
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

        <div className="agentops-workbench relative min-h-0 flex-1 overflow-hidden">
          {isDesktopWorkbench ? (
            <ResizablePanelGroup
              id="agentops-horizontal-layout"
              orientation="horizontal"
              groupRef={horizontalGroupRef}
              defaultLayout={DEFAULT_LAYOUTS.horizontal}
              onLayoutChanged={(layout) => saveLayout("horizontal", layout)}
              resizeTargetMinimumSize={{ coarse: 28, fine: 14 }}
              className="hidden h-full min-[1100px]:flex"
            >
              <ResizablePanel id="runs" defaultSize="20%" minSize="15%">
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
                  onSelect={setSelected}
                />
              </ResizablePanel>
              <ResizableHandle
                aria-label="Resize run explorer"
                title="Drag to resize. Double-click to reset layout."
                onDoubleClick={resetLayout}
                className="agentops-resize-handle"
              />
              <ResizablePanel id="diagnostics" defaultSize="55%" minSize="37%">
                <section
                  className="agentops-panel flex h-full min-h-0 min-w-0 flex-col overflow-hidden"
                  aria-label="Run diagnostics"
                >
                  <RunOverview
                    run={selected}
                    mode={mode}
                    incidentCause={
                      diagnosticsQuery.data?.failure_attribution.primary_cause ===
                      "NONE"
                        ? undefined
                        : diagnosticsQuery.data?.failure_attribution.primary_cause
                    }
                  />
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
                      <ResizablePanelGroup
                        id="agentops-vertical-layout"
                        orientation="vertical"
                        groupRef={verticalGroupRef}
                        defaultLayout={DEFAULT_LAYOUTS.vertical}
                        onLayoutChanged={(layout) =>
                          saveLayout("vertical", layout)
                        }
                        resizeTargetMinimumSize={{ coarse: 44, fine: 30 }}
                        className="min-h-0 flex-1"
                      >
                        <ResizablePanel
                          id="trace"
                          defaultSize="43%"
                          minSize="22%"
                        >
                          <div
                            role="region"
                            aria-label="Trace events"
                            className="h-full overflow-auto"
                          >
                            <TraceWaterfall
                              items={timelineQuery.data.items}
                              selectedSeq={selectedEvent?.seq}
                              onSelect={setSelectedEvent}
                              actions={
                                <FocusButton
                                  panel="trace"
                                  active={focusedPanel === "trace"}
                                  onClick={() => toggleFocus("trace")}
                                />
                              }
                            />
                          </div>
                        </ResizablePanel>
                        <ResizableHandle
                          aria-label="Resize trace and timeline panels"
                          title="Drag to resize. Double-click to reset layout."
                          onDoubleClick={resetLayout}
                          className="agentops-resize-handle agentops-vertical-resize-handle"
                        />
                        <ResizablePanel
                          id="timeline"
                          defaultSize="57%"
                          minSize="22%"
                        >
                          <div className="flex h-full min-h-0 flex-col">
                            <div className="agentops-divider flex items-center border-b px-5 py-3.5">
                              <h3 className="text-sm font-semibold">
                                Execution Timeline
                              </h3>
                              <span className="agentops-muted ml-auto text-xs tabular-nums">
                                {timelineQuery.data.items.length} events
                              </span>
                              <FocusButton
                                panel="timeline"
                                active={focusedPanel === "timeline"}
                                onClick={() => toggleFocus("timeline")}
                              />
                            </div>
                            <PhaseFilter
                              value={phaseFilter}
                              onChange={setPhaseFilter}
                            />
                            <div className="min-h-0 flex-1 overflow-auto">
                              <Timeline
                                items={timelineQuery.data.items}
                                onSelect={setSelectedEvent}
                              />
                            </div>
                          </div>
                        </ResizablePanel>
                      </ResizablePanelGroup>
                    </>
                  ) : null}
                </section>
              </ResizablePanel>
              <ResizableHandle
                aria-label="Resize root cause panel"
                title="Drag to resize. Double-click to reset layout."
                onDoubleClick={resetLayout}
                className="agentops-resize-handle"
              />
              <ResizablePanel id="cause" defaultSize="25%" minSize="18%">
                {diagnosticsQuery.data && selected ? (
                  <DiagnosticsPanel
                    failure={diagnosticsQuery.data.failure_attribution}
                    threadId={selected.thread_id}
                    runId={selected.run_id}
                    headerAction={
                      <FocusButton
                        panel="cause"
                        active={focusedPanel === "cause"}
                        onClick={() => toggleFocus("cause")}
                      />
                    }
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
              </ResizablePanel>
            </ResizablePanelGroup>
          ) : null}

          {!isDesktopWorkbench ? (
            <div className="grid h-full min-h-0 grid-cols-1 gap-2.5">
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
                <RunOverview
                  run={selected}
                  mode={mode}
                  incidentCause={
                    diagnosticsQuery.data?.failure_attribution.primary_cause ===
                    "NONE"
                      ? undefined
                      : diagnosticsQuery.data?.failure_attribution.primary_cause
                  }
                />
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
                      role="region"
                      aria-label="Trace events"
                      className={`${compactView === "trace" ? "block" : "hidden"} agentops-divider max-h-[min(52vh,34rem)] shrink-0 overflow-x-auto overflow-y-auto border-b min-[1100px]:block`}
                    >
                      <TraceWaterfall
                        items={timelineQuery.data.items}
                        selectedSeq={selectedEvent?.seq}
                        onSelect={setSelectedEvent}
                      />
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
                      <PhaseFilter
                        value={phaseFilter}
                        onChange={setPhaseFilter}
                      />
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
          ) : null}
        </div>
      </div>
      <EventDetailSheet
        item={selectedEvent}
        onClose={() => setSelectedEvent(null)}
      />
    </main>
  );
}
