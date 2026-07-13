# FlowLens Phase 3 Dashboard And Replay Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a polished independent AgentOps dashboard that works against both the real Gateway and seven no-key Replay scenarios, then package the Replay mode as a static GitHub Pages application.

**Architecture:** Put response schemas, source interfaces, query hooks, and AgentOps UI components under shared frontend modules. Next.js injects a remote or replay source into `/agentops`; a small Vite entry imports the same components and injects the replay source for static hosting.

**Tech Stack:** TypeScript 5.8, React 19, Next.js 16, TanStack Query, Zod, Tailwind CSS, Lucide React, Vite 7, Vitest, Testing Library, Playwright

## Global Constraints

- The first screen is the usable AgentOps workspace, not a marketing landing page.
- Use the accepted layout: Run Explorer left, Metrics/Timeline center, Root Cause right.
- Reuse existing design tokens and Lucide icons; cards have at most 8px radius and are not nested.
- Do not display raw memory, credentials, or unredacted event content.
- Stable dimensions must prevent Metrics, filters, and Timeline rows from shifting during loading.
- Support desktop and mobile without overlapping or clipped text.
- Replay and Remote modes use identical `DiagnosticsSource` and Zod contracts.
- The static demo has no auth, backend, LLM, or API-key dependency.

---

## File Structure

- Create: `frontend/src/core/agentops/types.ts` - inferred public TypeScript types.
- Create: `frontend/src/core/agentops/schemas.ts` - Zod response and fixture schemas.
- Create: `frontend/src/core/agentops/source.ts` - `DiagnosticsSource` interface.
- Create: `frontend/src/core/agentops/remote-source.ts` - Gateway implementation.
- Create: `frontend/src/core/agentops/replay-source.ts` - fixture implementation.
- Create: `frontend/src/core/agentops/context.tsx` - source provider.
- Create: `frontend/src/core/agentops/hooks.ts` - React Query hooks and polling rules.
- Create: `frontend/src/core/agentops/export.ts` - safe client-side download helper.
- Create: `frontend/src/core/agentops/fixtures/*.json` - seven scenarios.
- Create: `frontend/src/core/agentops/fixtures/index.ts` - fixture registry.
- Create: `frontend/src/components/agentops/agentops-workspace.tsx`.
- Create: `frontend/src/components/agentops/run-explorer.tsx`.
- Create: `frontend/src/components/agentops/metrics-strip.tsx`.
- Create: `frontend/src/components/agentops/timeline.tsx`.
- Create: `frontend/src/components/agentops/timeline-row.tsx`.
- Create: `frontend/src/components/agentops/diagnostics-panel.tsx`.
- Create: `frontend/src/components/agentops/event-detail-sheet.tsx`.
- Create: `frontend/src/components/agentops/phase-filter.tsx`.
- Create: `frontend/src/components/agentops/states.tsx`.
- Create: `frontend/src/components/agentops/index.ts`.
- Create: `frontend/src/app/agentops/page.tsx`.
- Create: `frontend/src/app/agentops/agentops-page.tsx`.
- Modify: `frontend/src/components/workspace/workspace-nav-menu.tsx` - AgentOps navigation entry.
- Create: `frontend/agentops-demo/index.html`.
- Create: `frontend/agentops-demo/main.tsx`.
- Create: `frontend/vite.agentops-demo.config.ts`.
- Create: `frontend/playwright.agentops-demo.config.ts`.
- Modify: `frontend/package.json`, `frontend/pnpm-lock.yaml`, `frontend/vitest.config.ts`.
- Create: `frontend/tests/unit/core/agentops/schemas.test.ts`.
- Create: `frontend/tests/unit/core/agentops/replay-source.test.ts`.
- Create: `frontend/tests/unit/core/agentops/remote-source.test.ts`.
- Create: `frontend/tests/unit/components/agentops-workspace.test.tsx`.
- Create: `frontend/tests/e2e/agentops.spec.ts`.
- Create: `frontend/tests/e2e/agentops-demo.spec.ts`.

### Task 1: Add Frontend Test And Static-Build Tooling

**Files:**
- Modify: `package.json`, lockfile, Vitest config.
- Create: `frontend/tests/unit/setup.ts`.

**Interfaces:**
- Produces scripts: `agentops:demo:dev`, `agentops:demo:build`, `agentops:demo:preview`, `test:e2e:agentops-demo`.

- [ ] **Step 1: Add explicit development dependencies**

Run:

```powershell
cd frontend
pnpm add -D vite@^7.3.1 jsdom @testing-library/react @testing-library/user-event @testing-library/jest-dom
pnpm add -D @vitejs/plugin-react
```

Expected: package and lockfile update without peer-dependency errors.

- [ ] **Step 2: Add scripts**

```json
{
  "agentops:demo:dev": "vite --config vite.agentops-demo.config.ts",
  "agentops:demo:build": "vite build --config vite.agentops-demo.config.ts",
  "agentops:demo:preview": "vite preview --config vite.agentops-demo.config.ts",
  "test:e2e:agentops-demo": "playwright test --config playwright.agentops-demo.config.ts"
}
```

- [ ] **Step 3: Configure component tests**

Extend Vitest include to `tests/unit/**/*.test.{ts,tsx}`, set `environment: "jsdom"` for `tests/unit/components/**`, and load `@testing-library/jest-dom/vitest` from a new `frontend/tests/unit/setup.ts`.

- [ ] **Step 4: Verify baseline frontend tests**

Run: `pnpm test`
Expected: existing frontend tests pass before AgentOps components are added.

- [ ] **Step 5: Commit**

```powershell
git add frontend/package.json frontend/pnpm-lock.yaml frontend/vitest.config.ts frontend/tests/unit/setup.ts
git commit -m "test(flowlens): prepare AgentOps frontend testing"
```

### Task 2: Define Zod Contracts And DiagnosticsSource

**Files:**
- Create: `types.ts`, `schemas.ts`, `source.ts`, schema tests.

**Interfaces:**
- Produces: `RunSummary`, `RunListPage`, `TimelineItem`, `TimelinePage`, `RunMetrics`, `FailureAttribution`, `DiagnosticsResponse`, `ExplanationResponse`.
- Produces: `DiagnosticsSource` methods shown below.

- [ ] **Step 1: Write failing schema tests**

```typescript
test("diagnostics schema accepts a complete FlowLens response", () => {
  const result = diagnosticsResponseSchema.parse(validDiagnostics);
  expect(result.failure_attribution.primary_cause).toBe("TOOL_ERROR");
});

test("timeline schema rejects raw memory text", () => {
  expect(() => timelineItemSchema.parse({ ...validItem, metadata: { memory_text: "private" } })).toThrow();
});
```

- [ ] **Step 2: Verify RED**

Run: `pnpm test tests/unit/core/agentops/schemas.test.ts`
Expected: fail because schemas do not exist.

- [ ] **Step 3: Implement schemas and inferred types**

Define `timelinePhaseSchema` with all nine phases and `dataCompletenessSchema` with `complete`, `partial`, `degraded`. Use `.passthrough()` only at top-level backward-compatible responses; use strict metadata safety refinement to reject sensitive keys recursively in Replay fixtures.

In `types.ts`, export only `z.infer<typeof ...>` aliases to prevent schema/type drift.

- [ ] **Step 4: Define the source interface**

```typescript
export interface DiagnosticsSource {
  listRuns(input: { cursor?: string; status?: string; limit?: number }): Promise<RunListPage>;
  getTimeline(threadId: string, runId: string, input?: { afterSeq?: number; limit?: number; phases?: TimelinePhase[] }): Promise<TimelinePage>;
  getDiagnostics(threadId: string, runId: string): Promise<DiagnosticsResponse>;
  exportDiagnostics(threadId: string, runId: string): Promise<DiagnosticsResponse>;
  explain(threadId: string, runId: string, locale: "en" | "zh"): Promise<ExplanationResponse>;
}
```

- [ ] **Step 5: Verify GREEN and commit**

Run: `pnpm test tests/unit/core/agentops/schemas.test.ts`
Expected: pass.

```powershell
git add frontend/src/core/agentops/types.ts frontend/src/core/agentops/schemas.ts frontend/src/core/agentops/source.ts frontend/tests/unit/core/agentops/schemas.test.ts
git commit -m "feat(flowlens): define frontend diagnostic contracts"
```

### Task 3: Build Seven Replay Fixtures And Source

**Files:**
- Create fixtures, registry, replay source, tests.

**Interfaces:**
- Produces: `replayScenarios: ReplayScenario[]`.
- Produces: `createReplayDiagnosticsSource(initialScenarioId?: string): DiagnosticsSource`.

- [ ] **Step 1: Write failing Replay source tests**

```typescript
test("replay registry contains all required failure modes", () => {
  expect(replayScenarios.map((item) => item.primaryCause)).toEqual([
    "NONE", "TOOL_ERROR", "SUBAGENT_TIMEOUT", "GUARDRAIL_DENIED",
    "CHECKPOINT_ROLLBACK", "MCP_AUTH_ERROR", "MEMORY_INJECTION_FAILED",
  ]);
});

test("replay source returns the same contracts as remote mode", async () => {
  const source = createReplayDiagnosticsSource("mcp-auth-error");
  expect(runListPageSchema.parse(await source.listRuns({}))).toBeTruthy();
  expect(diagnosticsResponseSchema.parse(await source.getDiagnostics("demo", "mcp-auth-error"))).toBeTruthy();
});
```

- [ ] **Step 2: Verify RED**

Run: `pnpm test tests/unit/core/agentops/replay-source.test.ts`
Expected: fail because fixtures/source do not exist.

- [ ] **Step 3: Create versioned fixtures**

Each JSON uses:

```json
{
  "fixture_version": 1,
  "id": "tool-error",
  "run": {},
  "timeline": {},
  "diagnostics": {}
}
```

Use realistic but synthetic identifiers and summaries. Do not include copied user prompts, secrets, or private memory. Each failure fixture must contain at least one evidence `seq` present in its Timeline.

- [ ] **Step 4: Implement Replay source**

Return deep-cloned parsed fixtures so component tests cannot mutate the registry. `explain` returns a deterministic prewritten explanation with `status="replay"`; it never calls a model.

- [ ] **Step 5: Verify GREEN and commit**

Run: `pnpm test tests/unit/core/agentops/schemas.test.ts tests/unit/core/agentops/replay-source.test.ts`
Expected: pass.

```powershell
git add frontend/src/core/agentops/fixtures frontend/src/core/agentops/replay-source.ts frontend/tests/unit/core/agentops/replay-source.test.ts
git commit -m "feat(flowlens): add no-key diagnostic replays"
```

### Task 4: Implement Remote Source, Provider, And Query Hooks

**Files:**
- Create: `remote-source.ts`, `context.tsx`, `hooks.ts`.
- Create: remote source tests.

**Interfaces:**
- Produces: `createRemoteDiagnosticsSource(baseUrl?: string): DiagnosticsSource`.
- Produces: `DiagnosticsSourceProvider`, `useDiagnosticsSource`, `useAgentOpsRuns`, `useRunTimeline`, `useRunDiagnostics`.

- [ ] **Step 1: Write failing remote-source tests**

```typescript
test("remote source URL-encodes identifiers and parses responses", async () => {
  fetchWithAuth.mockResolvedValue(okJson(validDiagnostics));
  const source = createRemoteDiagnosticsSource("http://gateway");
  await source.getDiagnostics("thread/a", "run b");
  expect(fetchWithAuth).toHaveBeenCalledWith(
    "http://gateway/api/threads/thread%2Fa/runs/run%20b/diagnostics",
    { method: "GET" },
  );
});
```

- [ ] **Step 2: Verify RED**

Run: `pnpm test tests/unit/core/agentops/remote-source.test.ts`
Expected: fail because implementation is missing.

- [ ] **Step 3: Implement authenticated fetch and parsing**

Reuse `@/core/api/fetcher` and `getBackendBaseURL`. For every non-2xx response throw `AgentOpsApiError` containing status and safe detail. Parse all successful JSON with the Zod schema before returning it.

- [ ] **Step 4: Implement hooks and polling**

Use query keys beginning with `"agentops"`. Poll selected running runs every 2,000ms and return `false` for terminal status. Do not poll Replay source; expose `mode: "remote" | "replay"` from the provider.

- [ ] **Step 5: Verify GREEN and commit**

Run: `pnpm test tests/unit/core/agentops/remote-source.test.ts`
Expected: pass.

```powershell
git add frontend/src/core/agentops/remote-source.ts frontend/src/core/agentops/context.tsx frontend/src/core/agentops/hooks.ts frontend/tests/unit/core/agentops/remote-source.test.ts
git commit -m "feat(flowlens): connect dashboard data sources"
```

### Task 5: Build Workspace Shell And Run Explorer

**Files:**
- Create: `agentops-workspace.tsx`, `run-explorer.tsx`, `states.tsx`, component tests.

**Interfaces:**
- Produces: `AgentOpsWorkspace({ initialRunId?, mode })`.
- Produces: selected `{threadId, runId}` state shared with center/right panes.

- [ ] **Step 1: Write failing interaction test**

```tsx
test("selecting a run loads its diagnostics", async () => {
  renderWorkspaceWithReplay();
  await userEvent.click(await screen.findByRole("button", { name: /tool error/i }));
  expect(await screen.findByText("TOOL_ERROR")).toBeVisible();
});
```

- [ ] **Step 2: Verify RED**

Run: `pnpm test tests/unit/components/agentops-workspace.test.tsx`
Expected: fail because components are missing.

- [ ] **Step 3: Implement stable three-column shell**

Use CSS grid tracks `minmax(15rem, 18rem) minmax(28rem, 1fr) minmax(18rem, 22rem)` above 1,100px. Below that, keep Run Explorer as a drawer and Root Cause as a bottom sheet/tab so no text overlaps.

Run Explorer includes Search icon input, status segmented filter, loading skeleton, empty state, selected state, and last-updated text. Use buttons for selectable rows and expose clear accessible names.

- [ ] **Step 4: Verify GREEN and commit**

Run: `pnpm test tests/unit/components/agentops-workspace.test.tsx`
Expected: selection test passes.

```powershell
git add frontend/src/components/agentops/agentops-workspace.tsx frontend/src/components/agentops/run-explorer.tsx frontend/src/components/agentops/states.tsx frontend/tests/unit/components/agentops-workspace.test.tsx
git commit -m "feat(flowlens): add AgentOps run explorer"
```

### Task 6: Build Metrics And Timeline

**Files:**
- Create: `metrics-strip.tsx`, `timeline.tsx`, `timeline-row.tsx`, `phase-filter.tsx`.
- Extend component tests.

- [ ] **Step 1: Write failing filter and evidence tests**

```tsx
test("phase filter hides unrelated events and keeps evidence selectable", async () => {
  renderWorkspaceWithReplay("mcp-auth-error");
  await userEvent.click(await screen.findByRole("button", { name: "MCP" }));
  expect(screen.getByText(/mcp.oauth.error/i)).toBeVisible();
  expect(screen.queryByText(/memory.inject/i)).not.toBeInTheDocument();
});
```

- [ ] **Step 2: Verify RED**

Run: `pnpm test tests/unit/components/agentops-workspace.test.tsx`
Expected: fail because filters/timeline are absent.

- [ ] **Step 3: Implement stable metrics and timeline**

Metrics cells use fixed minimum widths and labels for Duration, Tokens, Tools/Errors, Subagents, MCP, Memory, Status. Timeline rows expose seq, phase icon/color, component, event type, status, duration, and hierarchy indentation capped at three visual levels.

Filter controls use a segmented control with `All`, `Model`, `Tool`, `Subagent`, `Middleware`, `MCP`, `Memory`, `Runtime` and horizontally scroll on narrow screens.

- [ ] **Step 4: Verify GREEN and commit**

Run: `pnpm test tests/unit/components/agentops-workspace.test.tsx`
Expected: filter test passes.

```powershell
git add frontend/src/components/agentops/metrics-strip.tsx frontend/src/components/agentops/timeline.tsx frontend/src/components/agentops/timeline-row.tsx frontend/src/components/agentops/phase-filter.tsx frontend/tests/unit/components/agentops-workspace.test.tsx
git commit -m "feat(flowlens): render run metrics and timeline"
```

### Task 7: Build Root Cause, Event Detail, Explanation, And Export

**Files:**
- Create: `diagnostics-panel.tsx`, `event-detail-sheet.tsx`, `export.ts`.
- Extend component tests.

- [ ] **Step 1: Write failing safety and action tests**

```tsx
test("root cause evidence opens the matching redacted event", async () => {
  renderWorkspaceWithReplay("tool-error");
  await userEvent.click(await screen.findByRole("button", { name: /evidence event 5/i }));
  expect(screen.getByRole("dialog", { name: /event 5 details/i })).toBeVisible();
  expect(screen.queryByText(/secret/i)).not.toBeInTheDocument();
});

test("export uses source export contract", async () => {
  const source = renderWorkspaceWithMockSource();
  await userEvent.click(screen.getByRole("button", { name: /export diagnostics/i }));
  expect(source.exportDiagnostics).toHaveBeenCalledOnce();
});
```

- [ ] **Step 2: Verify RED**

Run: `pnpm test tests/unit/components/agentops-workspace.test.tsx`
Expected: fail on missing actions.

- [ ] **Step 3: Implement right panel and dialog**

Show primary cause, confidence, rule-based label, root cause, evidence buttons, contributing causes, and suggested action. Hide the LLM button in Replay mode only if fixture explanation is absent; in Remote mode call `source.explain` and show independent loading/error state.

Event metadata renders as a definition list, not raw executable HTML. Export uses `Blob`, `URL.createObjectURL`, and filename `flowlens-{runId}.json`, then revokes the URL.

- [ ] **Step 4: Verify GREEN and commit**

Run: `pnpm test tests/unit/components/agentops-workspace.test.tsx`
Expected: all component tests pass.

```powershell
git add frontend/src/components/agentops/diagnostics-panel.tsx frontend/src/components/agentops/event-detail-sheet.tsx frontend/src/core/agentops/export.ts frontend/tests/unit/components/agentops-workspace.test.tsx
git commit -m "feat(flowlens): expose diagnostic evidence and export"
```

### Task 8: Add Next.js AgentOps Route And Navigation

**Files:**
- Create: `src/app/agentops/page.tsx`, `agentops-page.tsx`.
- Modify: workspace navigation and root metadata.
- Create: `tests/e2e/agentops.spec.ts`.

- [ ] **Step 1: Write failing E2E route test**

```typescript
test("AgentOps route opens the replay workspace without a model key", async ({ page }) => {
  await page.goto("/agentops?mode=replay&scenario=tool-error");
  await expect(page.getByRole("heading", { name: "FlowLens AgentOps" })).toBeVisible();
  await expect(page.getByText("TOOL_ERROR")).toBeVisible();
});
```

- [ ] **Step 2: Implement route and source selection**

`page.tsx` is a thin server component. `agentops-page.tsx` is client-side and selects Replay only when `mode=replay`; otherwise it uses Remote. Invalid Replay scenario ids fall back to the success fixture and show a non-blocking warning.

Add an Activity/Layers-style Lucide icon labeled `AgentOps` to the existing workspace navigation. Update root metadata title to `FlowLens AgentOps` and description to the approved one-line positioning.

- [ ] **Step 3: Run unit/build/E2E**

```powershell
pnpm check
pnpm test
pnpm build
pnpm exec playwright test tests/e2e/agentops.spec.ts
```

Expected: all commands pass.

- [ ] **Step 4: Commit**

```powershell
git add frontend/src/app/agentops frontend/src/app/layout.tsx frontend/src/components/workspace/workspace-nav-menu.tsx frontend/tests/e2e/agentops.spec.ts
git commit -m "feat(flowlens): add AgentOps application route"
```

### Task 9: Add Shared Vite Static Demo

**Files:**
- Create: `agentops-demo/index.html`, `agentops-demo/main.tsx`, Vite config, Playwright demo config.
- Create: `tests/e2e/agentops-demo.spec.ts`.

- [ ] **Step 1: Write static E2E test**

```typescript
test("static demo switches failure scenarios", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /mcp auth error/i }).click();
  await expect(page.getByText("MCP_AUTH_ERROR")).toBeVisible();
});
```

- [ ] **Step 2: Implement Vite entry**

Render the same `AgentOpsWorkspace` under `DiagnosticsSourceProvider` with `createReplayDiagnosticsSource()`. Import existing global Tailwind output through the shared app stylesheet; do not fork component CSS.

Vite config:

```typescript
export default defineConfig({
  root: resolve(__dirname, "agentops-demo"),
  base: process.env.VITE_BASE_PATH || "/",
  resolve: { alias: { "@": resolve(__dirname, "src") } },
  plugins: [react()],
  build: { outDir: resolve(__dirname, "dist-agentops-demo"), emptyOutDir: true },
});
```

- [ ] **Step 3: Build and run static E2E**

```powershell
pnpm agentops:demo:build
pnpm test:e2e:agentops-demo
```

Expected: build output exists under `frontend/dist-agentops-demo` and E2E passes.

- [ ] **Step 4: Commit**

```powershell
git add frontend/agentops-demo frontend/vite.agentops-demo.config.ts frontend/playwright.agentops-demo.config.ts frontend/tests/e2e/agentops-demo.spec.ts frontend/package.json frontend/pnpm-lock.yaml
git commit -m "feat(flowlens): add static AgentOps replay demo"
```

### Task 10: Responsive Visual Verification

**Files:**
- Verify the AgentOps components created in Tasks 5-7; every visual defect must first receive a focused Testing Library or Playwright regression assertion in the owning task's test file before its component is changed.

- [ ] **Step 1: Run full Phase 3 gate**

Run the exact Phase 3 commands from the master plan.
Expected: all commands pass.

- [ ] **Step 2: Capture Playwright screenshots**

Capture at:

```text
1440x900 desktop
1024x768 compact desktop
390x844 mobile
```

For each viewport verify the Run selector, Metrics, Timeline, Root Cause, and event dialog are visible without overlap or horizontal page overflow. Component-internal horizontal scrolling is allowed only for phase filters and wide metadata.

- [ ] **Step 3: Check canvas and visible text**

Use Playwright assertions:

```typescript
expect(await page.locator("body").evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
await expect(page.getByText("TOOL_ERROR")).toBeVisible();
await expect(page.getByText("Execution Timeline")).toBeVisible();
```

- [ ] **Step 4: Commit visual fixes and test evidence**

Do not commit transient Playwright traces. Commit only stable E2E specs and product code.

```powershell
git diff --check
git add frontend/src/components/agentops frontend/tests/e2e
git commit -m "fix(flowlens): polish responsive AgentOps workspace"
```
