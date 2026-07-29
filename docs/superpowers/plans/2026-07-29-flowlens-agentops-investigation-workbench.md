# FlowLens AgentOps Investigation Workbench Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform AgentOps into a responsive, evidence-led Trace-first investigation workbench while preserving all current diagnostics behavior and API contracts.

**Architecture:** Keep the existing diagnostics-source queries and replay/remote modes. Add a scoped AgentOps design-token stylesheet, a `RunOverview` presentational component, and a pure `TraceWaterfall` derived from normalized Timeline items. Compose them inside the existing workspace and restyle existing panes without changing source contracts.

**Tech Stack:** Next.js 16, React 19, TypeScript 5.8, Tailwind CSS v4, Lucide React, TanStack Query, Vitest, Playwright.

## Global Constraints

- Preserve existing `/agentops` route, source contracts, remote/replay modes, filters, Explain, Export, evidence navigation, and event-detail redaction.
- Use only existing dependencies and real query data; do not modify backend schemas or APIs.
- Scope visual tokens to `.agentops-shell`; use the existing system font stack and `prefers-reduced-motion` behavior.
- No large gradients, neon effects, card-stack layout, excessive shadow, or horizontal page overflow.
- Validate with `pnpm.cmd test`, `pnpm.cmd check`, and `pnpm.cmd test:e2e:agentops-demo`.

---

## File Structure

- Create `frontend/src/styles/agentops.css`: AgentOps-only colors, spacing, typography, control, status, and motion tokens.
- Modify `frontend/src/styles/globals.css`: import the AgentOps token stylesheet.
- Create `frontend/src/components/agentops/run-overview.tsx`: selected-run identity and status header.
- Create `frontend/src/components/agentops/trace-waterfall.tsx`: pure trace-bar projection and selectable waterfall component.
- Modify `frontend/src/components/agentops/agentops-workspace.tsx`: compose workbench, overview, waterfall, existing Timeline, and responsive tabs/drawer.
- Modify `frontend/src/components/agentops/{metrics-strip,run-explorer,timeline,timeline-row,diagnostics-panel,event-detail-sheet}.tsx`: apply scoped surfaces, controls, status hierarchy, and responsive layout classes without changing public props.
- Create `frontend/tests/unit/components/trace-waterfall.test.tsx`: verify timestamp/duration projection and selection behavior.
- Modify `frontend/tests/unit/components/agentops-workspace.test.tsx`: verify overview, waterfall, and existing evidence navigation.
- Modify `frontend/tests/e2e/agentops-demo.spec.ts`: assert Trace Waterfall works at desktop/tablet/mobile and retain overflow check.

## Task 1: Scope AgentOps Design Tokens and Run Identity Header

**Files:**
- Create: `frontend/src/styles/agentops.css`
- Modify: `frontend/src/styles/globals.css`
- Create: `frontend/src/components/agentops/run-overview.tsx`
- Modify: `frontend/tests/unit/components/agentops-workspace.test.tsx`

**Interfaces:**
- Consumes: `RunSummary` from `@/core/agentops/types` and `mode: "remote" | "replay"`.
- Produces: `RunOverview({ run, mode }: { run: RunSummary | null; mode: "remote" | "replay" })`.

- [ ] **Step 1: Write the failing run overview test**

```tsx
expect(await screen.findByText("Run context")).toBeVisible();
expect(screen.getByText(/Thread:/)).toBeVisible();
expect(screen.getByText(/Replay data source/)).toBeVisible();
```

- [ ] **Step 2: Run the unit test to verify it fails**

Run: `pnpm.cmd vitest run tests/unit/components/agentops-workspace.test.tsx`

Expected: FAIL because `Run context` and the source label are not rendered.

- [ ] **Step 3: Add scoped tokens and the header component**

```tsx
export function RunOverview({ run, mode }: { run: RunSummary | null; mode: "remote" | "replay" }) {
  return <section className="agentops-run-overview" aria-label="Run context">...</section>;
}
```

Define `--agentops-surface`, `--agentops-canvas`, `--agentops-ink`, `--agentops-muted`, `--agentops-border`, `--agentops-accent`, semantic status variables, `--agentops-radius`, and `--agentops-motion` under `.agentops-shell`. Import the stylesheet after Tailwind imports.

- [ ] **Step 4: Run the unit test to verify it passes**

Run: `pnpm.cmd vitest run tests/unit/components/agentops-workspace.test.tsx`

Expected: PASS with the existing replay interaction tests still green.

- [ ] **Step 5: Commit the task**

```powershell
git add frontend/src/styles/agentops.css frontend/src/styles/globals.css frontend/src/components/agentops/run-overview.tsx frontend/tests/unit/components/agentops-workspace.test.tsx
git commit -m "feat(agentops): add workbench design tokens"
```

## Task 2: Build the Real-data Trace Waterfall

**Files:**
- Create: `frontend/src/components/agentops/trace-waterfall.tsx`
- Create: `frontend/tests/unit/components/trace-waterfall.test.tsx`

**Interfaces:**
- Consumes: `items: TimelineItem[]`, `selectedSeq?: number`, and `onSelect?: (item: TimelineItem) => void`.
- Produces: `TraceWaterfall({ items, selectedSeq, onSelect })` and exported `buildTraceRows(items)` returning rows with `item`, `offsetPercent`, `widthPercent`, and `depth`.

- [ ] **Step 1: Write failing projection and interaction tests**

```tsx
expect(buildTraceRows(items)[1]).toMatchObject({ offsetPercent: 50, widthPercent: 50, depth: 1 });
await user.click(screen.getByRole("button", { name: /trace event 2/i }));
expect(onSelect).toHaveBeenCalledWith(items[1]);
```

Use deterministic ISO timestamps with a 200ms total trace window and one item whose `parent_span_id` targets the first item. Add a zero-duration item and assert it renders a visible minimum-width marker.

- [ ] **Step 2: Run the focused test to verify it fails**

Run: `pnpm.cmd vitest run tests/unit/components/trace-waterfall.test.tsx`

Expected: FAIL because `buildTraceRows` and `TraceWaterfall` do not exist.

- [ ] **Step 3: Implement trace derivation and rendering**

```tsx
const rows = buildTraceRows(items);
return <section aria-label="Execution trace"><h3>Trace Waterfall</h3>{rows.map(renderTraceRow)}</section>;
```

Parse timestamps with `Date.parse`, use the earliest valid timestamp as the origin, and normalize the latest `timestamp + duration_ms` as the end. If timestamps are invalid or all durations are absent, render a compact chronological fallback list. Clamp each bar to 2%-100% so zero-duration events remain inspectable. Derive nesting with the existing cycle-safe parent-span traversal pattern.

- [ ] **Step 4: Run focused tests to verify they pass**

Run: `pnpm.cmd vitest run tests/unit/components/trace-waterfall.test.tsx`

Expected: PASS for normal, zero-duration, invalid-timestamp, and selection cases.

- [ ] **Step 5: Commit the task**

```powershell
git add frontend/src/components/agentops/trace-waterfall.tsx frontend/tests/unit/components/trace-waterfall.test.tsx
git commit -m "feat(agentops): add timeline trace waterfall"
```

## Task 3: Compose the A1 Investigation Workbench

**Files:**
- Modify: `frontend/src/components/agentops/agentops-workspace.tsx`
- Modify: `frontend/src/components/agentops/metrics-strip.tsx`
- Modify: `frontend/src/components/agentops/timeline.tsx`
- Modify: `frontend/tests/unit/components/agentops-workspace.test.tsx`

**Interfaces:**
- Consumes: `RunOverview`, `TraceWaterfall`, existing `RunExplorer`, `MetricsStrip`, `Timeline`, and `DiagnosticsPanel`.
- Produces: a desktop three-surface workbench and existing tablet/mobile drawer plus tabs.

- [ ] **Step 1: Add failing composition assertions**

```tsx
expect(await screen.findByRole("region", { name: "Run context" })).toBeVisible();
expect(screen.getByRole("region", { name: "Execution trace" })).toBeVisible();
```

- [ ] **Step 2: Run the workspace test to verify it fails**

Run: `pnpm.cmd vitest run tests/unit/components/agentops-workspace.test.tsx`

Expected: FAIL because the new labelled regions are absent.

- [ ] **Step 3: Integrate components and selection state**

```tsx
<RunOverview run={selected} mode={mode} />
<TraceWaterfall items={timelineQuery.data.items} selectedSeq={selectedEvent?.seq} onSelect={setSelectedEvent} />
<Timeline items={timelineQuery.data.items} onSelect={setSelectedEvent} />
```

Place overview and metrics above the center surface. Preserve compact controls; add an `Trace` tab alongside Timeline and Root Cause below the desktop breakpoint. Use semantic `<section>` and `<aside>` labels for testing and assistive technology.

- [ ] **Step 4: Run the workspace test to verify it passes**

Run: `pnpm.cmd vitest run tests/unit/components/agentops-workspace.test.tsx`

Expected: PASS with filtering, evidence details, export, run context, and trace selection checks.

- [ ] **Step 5: Commit the task**

```powershell
git add frontend/src/components/agentops/agentops-workspace.tsx frontend/src/components/agentops/metrics-strip.tsx frontend/src/components/agentops/timeline.tsx frontend/tests/unit/components/agentops-workspace.test.tsx
git commit -m "feat(agentops): compose investigation workbench"
```

## Task 4: Restyle Existing Investigation Controls and Details

**Files:**
- Modify: `frontend/src/components/agentops/run-explorer.tsx`
- Modify: `frontend/src/components/agentops/timeline-row.tsx`
- Modify: `frontend/src/components/agentops/diagnostics-panel.tsx`
- Modify: `frontend/src/components/agentops/event-detail-sheet.tsx`
- Modify: `frontend/src/components/agentops/phase-filter.tsx`

**Interfaces:**
- Consumes: unchanged public component props and event callbacks.
- Produces: AgentOps-scoped surface, status, selected, hover, focus-visible, disabled, and reduced-motion states.

- [ ] **Step 1: Extend an existing behavior test before styling**

```tsx
await user.click(await screen.findByRole("button", { name: /tool error/i }));
await user.click(screen.getByRole("button", { name: "Evidence event 4" }));
expect(screen.getByRole("dialog", { name: /event 4 details/i })).toBeVisible();
```

Add assertions that selected run controls have `aria-pressed="true"` and phase controls remain keyboard-addressable.

- [ ] **Step 2: Run the workspace test to verify the retained behavior baseline**

Run: `pnpm.cmd vitest run tests/unit/components/agentops-workspace.test.tsx`

Expected: PASS before presentation-only changes.

- [ ] **Step 3: Apply the scoped design classes**

Use `agentops-panel`, `agentops-control`, `agentops-status-*`, `agentops-eyebrow`, and `agentops-focus-ring` classes. Keep borders at low contrast, radii at 8-12px, and shadows restricted to drawers/detail sheets/hovered selectable rows. Keep button labels for Explain and Export and preserve loading/disabled states.

- [ ] **Step 4: Run the workspace test after styling**

Run: `pnpm.cmd vitest run tests/unit/components/agentops-workspace.test.tsx`

Expected: PASS with existing accessibility names and interactions unchanged.

- [ ] **Step 5: Commit the task**

```powershell
git add frontend/src/components/agentops/run-explorer.tsx frontend/src/components/agentops/timeline-row.tsx frontend/src/components/agentops/diagnostics-panel.tsx frontend/src/components/agentops/event-detail-sheet.tsx frontend/src/components/agentops/phase-filter.tsx
git commit -m "style(agentops): refine diagnostic surfaces"
```

## Task 5: Verify the Responsive Demonstration Experience

**Files:**
- Modify: `frontend/tests/e2e/agentops-demo.spec.ts`
- Modify: `frontend/scripts/capture-agentops-screenshots.mjs` only if current capture paths omit the new trace screen.

**Interfaces:**
- Consumes: the static replay demo and stable accessible labels from Tasks 1-4.
- Produces: desktop, tablet, and mobile E2E evidence with no horizontal overflow.

- [ ] **Step 1: Write failing E2E expectations for the trace surface**

```tsx
await expect(page.getByRole("region", { name: "Execution trace" })).toBeVisible();
await page.getByRole("button", { name: /trace event 4/i }).click();
await expect(page.getByRole("dialog", { name: "Event 4 details" })).toBeVisible();
```

For compact viewports, select the `Trace` tab before the assertion and continue to assert that `body.scrollWidth <= body.clientWidth`.

- [ ] **Step 2: Run the focused E2E test to verify it fails before integration**

Run: `pnpm.cmd test:e2e:agentops-demo -- --grep "layout keeps diagnostics usable"`

Expected: FAIL until the Trace tab and trace labels are implemented.

- [ ] **Step 3: Update test selectors and screenshot capture**

Keep the existing MCP scenario switch, Root Cause evidence interaction, and mobile Run Explorer drawer behavior. Add screenshots after the Trace view is visible at 1440x900, 1024x768, and 390x844.

- [ ] **Step 4: Run all frontend verification commands**

Run: `pnpm.cmd test`

Expected: PASS.

Run: `pnpm.cmd check`

Expected: exit code 0.

Run: `pnpm.cmd test:e2e:agentops-demo`

Expected: PASS with three viewport screenshots and no horizontal overflow.

- [ ] **Step 5: Commit the task**

```powershell
git add frontend/tests/e2e/agentops-demo.spec.ts frontend/scripts/capture-agentops-screenshots.mjs
git commit -m "test(agentops): verify responsive trace workbench"
```
