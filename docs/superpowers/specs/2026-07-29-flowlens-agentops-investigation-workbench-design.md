# FlowLens AgentOps Investigation Workbench Design

## Intent

Refresh the existing AgentOps page into a calm, evidence-led investigation workbench. The primary demo begins with a real DeerFlow run, then lets an interviewer move from a failed run to its execution trace, deterministic diagnosis, and the exact evidence event. Replay remains a stable fallback and uses the same UI and source contracts.

The visual direction is Apple-inspired in principle only: neutral surfaces, deliberate whitespace, restrained color, precise typography, and responsive micro-interactions. It is not an Apple website imitation and remains an operational tool rather than a marketing page.

## Boundaries

- Preserve all current routes, diagnostics-source contracts, remote and replay modes, filters, evidence selection, Explain, Export, and event-detail behavior.
- Do not change backend APIs, data schemas, or replace real data with display fixtures.
- Reuse the existing Next.js 16, React 19, Tailwind v4, Lucide, TanStack Query, and Playwright stack. Do not add dependencies.
- Scope visual tokens to AgentOps so the rest of DeerFlow retains its current design language.

## Investigation Flow

1. The Run Explorer selects a real `run_id` within a `thread_id`.
2. The workspace renders run identity, mode, model, status, and metrics from the existing run and diagnostics queries.
3. Timeline items are transformed locally into a derived trace presentation. Timestamps establish a relative start position; `duration_ms` establishes bar length; `span_id` and `parent_span_id` establish indentation. No trace data is invented.
4. Selecting a trace row or timeline event opens the existing redacted event-detail sheet.
5. Deterministic Diagnostics renders the primary cause, confidence, evidence sequence, contributing causes, suggested action, Explain, and Export. Evidence buttons target the corresponding timeline item.

`RunEventStore -> Timeline -> Metrics / Diagnostics -> Workbench` remains the data boundary. The page visualizes derived data and never writes Timeline entries.

## Layout

Desktop uses the approved A1 Trace-first Workbench composition within a centered, maximum-width operational canvas:

- A compact top bar holds product identity, mode/connectivity state, and non-intrusive action context.
- The Run Explorer remains a persistent left rail.
- The center investigation surface contains the selected-run header, a single grouped metrics band, Trace Waterfall, then the filterable normalized event Timeline.
- The right rail is the evidence-led Root Cause panel.

Panels are real work surfaces, not a grid of decorative cards: small 12px radii, thin neutral borders, subtle elevation only at interactive boundaries. On tablet and mobile, the Run Explorer becomes the existing drawer while Trace and Root Cause become explicit tabs. No horizontal page overflow is allowed.

## Visual System

Add an AgentOps-scoped token layer for neutral background/surface/text/border values, one cyan-teal interaction color, and muted semantic success/warning/error colors. Tokens cover radius, shadow, spacing, type scale, focus ring, and motion duration.

Typography uses the system stack: `-apple-system`, `BlinkMacSystemFont`, `SF Pro Display`, `SF Pro Text`, `Segoe UI`, `PingFang SC`, and `Microsoft YaHei`. Chinese body copy uses a 1.6 line height. Monospace remains limited to identifiers, event types, and metadata.

Motion is limited to 150-300ms opacity, color, and small transform transitions. `prefers-reduced-motion` disables non-essential transitions.

## Components

- `AgentOpsWorkspace`: introduces the workbench shell and selected-run context without owning presentation-specific calculations.
- `RunOverview`: a new component for run/thread/model identity, source mode, status, and completion context.
- `TraceWaterfall`: a new pure component deriving relative trace bars from existing timeline items. It shares selection with Timeline and is empty-safe.
- `MetricsStrip`, `RunExplorer`, `Timeline`, `TimelineRow`, `DiagnosticsPanel`, and `EventDetailSheet`: preserve their public behavior while adopting the shared AgentOps classes.
- `agentops.css`: scoped design tokens and reusable surface/control/state classes, imported by the global style entry.

## Error Handling and Accessibility

Existing loading, empty, and error states stay visible. Missing timestamps or durations render a compact timeline-row fallback rather than a misleading bar. Controls retain names and keyboard operation; selected state uses `aria-selected` or `aria-pressed`; focus is visible; disabled Explain and Export states remain clear.

## Verification

- Extend unit tests for waterfall ordering, zero/missing duration behavior, and evidence-to-event selection.
- Keep existing replay workspace tests for filtering, export, and redaction.
- Update Playwright AgentOps demo assertions for the new trace surface and preserve desktop, tablet, and mobile checks including no horizontal overflow.
- Run `pnpm.cmd test`, `pnpm.cmd check`, and `pnpm.cmd test:e2e:agentops-demo` on Windows. Capture desktop/tablet/mobile screenshots for visual inspection.

## Interview Demonstration

The demonstration begins in DeerFlow with a real task, then opens AgentOps in remote mode. The presenter identifies the same `run_id` and `thread_id`, reads the trace from Runtime to Model/Tool/MCP, opens root-cause evidence, and finally shows the export. Replay is described honestly as a deterministic fallback for rehearsing failure categories when a live fault is unavailable.
