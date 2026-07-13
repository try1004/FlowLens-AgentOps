# FlowLens Phase 4 Open-Source Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Package the verified FlowLens backend and dashboard as a reproducible open-source repository with one-command demos, CI, GitHub Pages, bilingual documentation, real visual evidence, and a release audit.

**Architecture:** Keep the connected Docker stack aligned with DeerFlow's existing Compose deployment, add a separate static Replay compose file, and make one root verification target orchestrate backend/frontend checks. Publish Pages only from the shared Vite Replay build after all contract and E2E gates pass.

**Tech Stack:** GNU Make, Docker Compose, Nginx, GitHub Actions, Markdown, Mermaid, Playwright, Python benchmark/security scripts

## Global Constraints

- Root branding is FlowLens AgentOps while clearly crediting DeerFlow in the first viewport and acknowledgements.
- Do not remove or rewrite upstream license/copyright history.
- GitHub Pages contains synthetic Replay data only.
- No README badge, test count, latency number, screenshot, or release note may be invented.
- Do not push, create a GitHub release, change the default branch, or create a tag without explicit user approval.
- Release worktree must be clean and contain no `.superpowers`, Playwright trace, local database, `.env`, token, or user memory artifacts.

---

## File Structure

- Modify: `README.md` - English FlowLens project entry.
- Modify: `README_zh.md` - complete Chinese project entry.
- Create: `NOTICE` - upstream attribution and FlowLens additions.
- Create: `CHANGELOG.md` - `v0.1.0` release notes based on verified work.
- Modify: `CONTRIBUTING.md` - FlowLens development/test/event guidelines while preserving upstream contribution links.
- Modify: `.gitignore` - ignore brainstorm and generated test artifacts.
- Create: `docs/architecture.md`.
- Create: `docs/event-schema.md`.
- Create: `docs/failure-attribution.md`.
- Create: `docs/demo-guide.md`.
- Create: `docs/assets/flowlens-agentops-dashboard.png`.
- Create: `docs/assets/flowlens-agentops-mobile.png`.
- Create: `frontend/Dockerfile.agentops-demo`.
- Create: `docker/docker-compose-flowlens-demo.yaml`.
- Modify: `Makefile` - `flowlens-demo`, `flowlens-check`, `flowlens-benchmark`, `flowlens-stop`.
- Create: `.github/workflows/flowlens-ci.yml`.
- Create: `.github/workflows/flowlens-pages.yml`.
- Create: `backend/scripts/benchmark_flowlens.py`.
- Create: `scripts/check_flowlens_secrets.py`.
- Create: `scripts/check_flowlens_release.ps1`.
- Create: `backend/tests/test_flowlens_benchmark_contract.py`.
- Create: `backend/tests/test_flowlens_secret_scan.py` - load the root scanner through `importlib.util.spec_from_file_location` and test its pure functions.

### Task 1: Add No-Key Docker Replay And Root Make Targets

**Files:**
- Create static demo Dockerfile and compose file.
- Modify root Makefile.

**Interfaces:**
- Produces: `make flowlens-demo`, `make flowlens-stop`, `make flowlens-check`, `make flowlens-benchmark`.

- [ ] **Step 1: Write a failing static-container smoke check**

Before implementation, run:

```powershell
docker compose -f docker/docker-compose-flowlens-demo.yaml config
```

Expected: fail because the compose file does not exist.

- [ ] **Step 2: Create static demo Dockerfile**

Use a two-stage image:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app/frontend
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN corepack enable && corepack prepare pnpm@10.26.2 --activate && pnpm install --frozen-lockfile
COPY frontend ./
RUN pnpm agentops:demo:build

FROM nginx:alpine
COPY --from=build /app/frontend/dist-agentops-demo /usr/share/nginx/html
EXPOSE 80
```

- [ ] **Step 3: Create Replay compose**

```yaml
services:
  flowlens-demo:
    build:
      context: ..
      dockerfile: frontend/Dockerfile.agentops-demo
    ports:
      - "${FLOWLENS_DEMO_PORT:-4173}:80"
    restart: unless-stopped
```

- [ ] **Step 4: Add Make targets**

```make
flowlens-demo:
	docker compose -f docker/docker-compose-flowlens-demo.yaml up --build

flowlens-stop:
	docker compose -f docker/docker-compose-flowlens-demo.yaml down

flowlens-check:
	cd backend && uv run pytest tests/test_flowlens_*.py tests/test_agentops_runs_api.py tests/test_thread_run_diagnostics_api.py -q
	cd backend && uv run ruff check packages/harness/deerflow/runtime/diagnostics app/gateway/routers/agentops.py app/gateway/routers/thread_runs.py
	cd frontend && pnpm check && pnpm test && pnpm build && pnpm agentops:demo:build
```

- [ ] **Step 5: Verify Compose and container**

Run:

```powershell
docker compose -f docker/docker-compose-flowlens-demo.yaml config
docker compose -f docker/docker-compose-flowlens-demo.yaml up -d --build
Invoke-WebRequest http://localhost:4173 -UseBasicParsing | Select-Object -ExpandProperty StatusCode
docker compose -f docker/docker-compose-flowlens-demo.yaml down
```

Expected: config succeeds and HTTP status is `200`.

- [ ] **Step 6: Commit**

```powershell
git add frontend/Dockerfile.agentops-demo docker/docker-compose-flowlens-demo.yaml Makefile
git commit -m "build(flowlens): add no-key Docker demo"
```

### Task 2: Add FlowLens CI And GitHub Pages Workflows

**Files:**
- Create: `.github/workflows/flowlens-ci.yml`.
- Create: `.github/workflows/flowlens-pages.yml`.
- Modify: `frontend/vite.agentops-demo.config.ts` to read `process.env.VITE_BASE_PATH || "/"`.

- [ ] **Step 1: Add unified CI workflow**

Implement these exact jobs and action versions:

```yaml
permissions:
  contents: read

jobs:
  backend-flowlens:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: "3.12"
      - uses: astral-sh/setup-uv@v7
      - run: uv sync --frozen
        working-directory: backend
      - run: uv run pytest tests/test_flowlens_*.py tests/test_agentops_runs_api.py tests/test_thread_run_diagnostics_api.py -q
        working-directory: backend
      - run: uv run ruff check packages/harness/deerflow/runtime/diagnostics app/gateway/routers/agentops.py app/gateway/routers/thread_runs.py
        working-directory: backend
  frontend-flowlens:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
      - run: corepack enable && corepack prepare pnpm@10.26.2 --activate
      - run: pnpm install --frozen-lockfile
        working-directory: frontend
      - run: pnpm check && pnpm test && pnpm build && pnpm agentops:demo:build
        working-directory: frontend
  agentops-e2e:
    needs: [backend-flowlens, frontend-flowlens]
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
      - run: corepack enable && corepack prepare pnpm@10.26.2 --activate
      - run: pnpm install --frozen-lockfile && pnpm exec playwright install --with-deps chromium
        working-directory: frontend
      - run: pnpm test:e2e:agentops-demo
        working-directory: frontend
```

Trigger on pull requests and pushes to `main` and `codex/**`.

- [ ] **Step 2: Add Pages workflow**

Trigger on pushes to `main` and `workflow_dispatch`. Required permissions:

```yaml
permissions:
  contents: read
  pages: write
  id-token: write
```

Build with:

```yaml
env:
  VITE_BASE_PATH: /${{ github.event.repository.name }}/
```

Upload `frontend/dist-agentops-demo` with `actions/upload-pages-artifact@v3`, configure Pages with `actions/configure-pages@v5`, then deploy using `actions/deploy-pages@v4`. The deploy job must depend on a build job that repeats the frozen pnpm install, `pnpm test`, `pnpm agentops:demo:build`, and artifact upload; set `environment.name` to `github-pages` and `environment.url` to `${{ steps.deployment.outputs.page_url }}`.

- [ ] **Step 3: Validate workflow syntax locally**

Run:

```powershell
@'
from pathlib import Path
import yaml
for path in [Path('.github/workflows/flowlens-ci.yml'), Path('.github/workflows/flowlens-pages.yml')]:
    yaml.safe_load(path.read_text(encoding='utf-8'))
    print(path)
'@ | uv run --project backend python -
```

Expected: both filenames print without YAML exceptions.

- [ ] **Step 4: Commit**

```powershell
git add .github/workflows/flowlens-ci.yml .github/workflows/flowlens-pages.yml frontend/vite.agentops-demo.config.ts
git commit -m "ci(flowlens): verify and deploy AgentOps demo"
```

### Task 3: Add Performance Benchmark And Secret Scanner

**Files:**
- Create benchmark, scanner, and tests.

**Interfaces:**
- Produces benchmark JSON with `event_count`, `iterations`, `median_ms`, `p95_ms`.
- Produces secret scan exit code 0 for clean tracked files and 1 with safe file/line findings.

- [ ] **Step 1: Write failing benchmark/scanner tests**

```python
def test_benchmark_result_has_stable_fields():
    result = run_benchmark(event_count=100, iterations=3)
    assert set(result) == {"event_count", "iterations", "median_ms", "p95_ms"}
    assert result["p95_ms"] >= 0

def test_secret_scanner_detects_token_without_printing_value(tmp_path):
    path = tmp_path / "bad.txt"
    path.write_text("api_key=sk-" + "x" * 32)
    findings = scan_paths([path])
    assert findings[0].path == path
    assert "sk-" not in findings[0].render()
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_flowlens_benchmark_contract.py tests/test_flowlens_secret_scan.py -q`
Expected: fail because scripts do not exist.

- [ ] **Step 3: Implement deterministic benchmark**

Generate synthetic events with fixed seed and realistic phase distribution. Benchmark `build_diagnostics_response` with `time.perf_counter_ns`, compute percentile using sorted samples, and output JSON. Do not include network/model calls.

- [ ] **Step 4: Implement tracked-file secret scan**

Get file paths from `git ls-files -z`. Scan text files for high-confidence credential assignments and bearer/private-key patterns. Exclude known test placeholders by exact allowlist path/value pairs, not broad regex suppression. Never print matched secret values.

- [ ] **Step 5: Verify and measure**

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_flowlens_benchmark_contract.py tests/test_flowlens_secret_scan.py -q
uv run python scripts/benchmark_flowlens.py --events 2000 --iterations 20 --output ..\docs\assets\flowlens-benchmark.json
cd ..
python scripts/check_flowlens_secrets.py
```

Expected: tests pass, benchmark JSON is generated, scanner exits 0. Record the actual p95; do not edit it.

- [ ] **Step 6: Commit**

```powershell
git add backend/scripts/benchmark_flowlens.py scripts/check_flowlens_secrets.py backend/tests/test_flowlens_benchmark_contract.py backend/tests/test_flowlens_secret_scan.py docs/assets/flowlens-benchmark.json
git commit -m "test(flowlens): measure diagnostics and scan secrets"
```

### Task 4: Rewrite Root README And Bilingual Documentation

**Files:**
- Modify/create all documentation files listed in File Structure.

- [ ] **Step 1: Capture verified facts before writing claims**

Run:

```powershell
make flowlens-check
git rev-list --count 88759015..HEAD
git diff --stat 88759015..HEAD
Get-Content docs/assets/flowlens-benchmark.json
```

Record actual test totals, commit count, changed-file/line statistics, and benchmark values in a temporary release note outside tracked files. Do not round values into stronger claims.

- [ ] **Step 2: Rewrite English README first viewport**

Required order:

```markdown
# FlowLens AgentOps
Evidence-driven observability and failure attribution for multi-agent runtimes.

[badges generated from verified workflows]
[English | 中文]
[real dashboard screenshot]
[Live Demo] [Quick Start] [Architecture]

> Built on DeerFlow 2.0 under the MIT License. DeerFlow provides the Agent runtime; FlowLens adds the diagnostics and AgentOps product layer documented below.
```

Then include problem, features, architecture, no-key demo, connected setup, diagnostic JSON, upstream-vs-FlowLens table, verification, security, docs, roadmap, contribution, license, acknowledgements.

- [ ] **Step 3: Write complete Chinese README**

Mirror the English document's factual claims and command blocks. Chinese wording may be more interview-friendly but cannot claim unmeasured production scale or user feedback.

- [ ] **Step 4: Write technical docs and NOTICE**

Use the approved design as source. Include exact event tables, attribution priority, API contracts, Replay scenarios, and demo walkthrough. `NOTICE` names ByteDance DeerFlow, links the upstream repository, states MIT inheritance, and lists FlowLens additions without claiming upstream modules.

- [ ] **Step 5: Verify documentation links and commands**

Run:

```powershell
rg -n "RunLens|runlens|TBD|TODO|localhost:64029|\.superpowers" README.md README_zh.md NOTICE CHANGELOG.md docs/architecture.md docs/event-schema.md docs/failure-attribution.md docs/demo-guide.md
rg -n "flowlens-demo|flowlens-check|agentops" README.md README_zh.md docs Makefile
```

Expected: first command has no stale naming, placeholders, brainstorm URL, or local mockup path. Second command shows documented commands and routes.

- [ ] **Step 6: Commit**

```powershell
git add README.md README_zh.md NOTICE CHANGELOG.md CONTRIBUTING.md docs/architecture.md docs/event-schema.md docs/failure-attribution.md docs/demo-guide.md
git commit -m "docs(flowlens): publish open-source project guide"
```

### Task 5: Generate Real Product Screenshots

**Files:**
- Create stable PNGs in `docs/assets`.
- Modify README image links.

- [ ] **Step 1: Start the verified Replay demo**

Run: `make flowlens-demo` in a persistent terminal.
Expected: `http://localhost:4173` returns the static AgentOps demo.

- [ ] **Step 2: Capture desktop and mobile screenshots with Playwright**

Use the `tool-error` scenario and deterministic reduced-motion settings. Capture:

```text
docs/assets/flowlens-agentops-dashboard.png at 1440x900
docs/assets/flowlens-agentops-mobile.png at 390x844
```

Wait for Timeline and Root Cause to be visible before capture. Do not use browser chrome or personal data.

- [ ] **Step 3: Inspect screenshots**

Verify no overlaps, clipped long labels, blank regions, secrets, local usernames, absolute paths, or browser notifications. Re-run Phase 3 visual checks after any UI fix.

- [ ] **Step 4: Add README images and commit**

```powershell
git add docs/assets/flowlens-agentops-dashboard.png docs/assets/flowlens-agentops-mobile.png README.md README_zh.md
git commit -m "docs(flowlens): add verified product screenshots"
```

### Task 6: Add Release Audit Script

**Files:**
- Create: `scripts/check_flowlens_release.ps1`.
- Modify: `.gitignore`.

- [ ] **Step 1: Implement audit checks**

The script exits non-zero when any check fails:

```powershell
$ErrorActionPreference = 'Stop'
git diff --check
python scripts/check_flowlens_secrets.py
docker compose -f docker/docker-compose-flowlens-demo.yaml config | Out-Null
if (rg -n 'RunLens|runlens|TBD|TODO|localhost:64029|\.superpowers' README.md README_zh.md NOTICE CHANGELOG.md docs/architecture.md docs/event-schema.md docs/failure-attribution.md docs/demo-guide.md) { throw 'Stale naming or placeholders found' }
if (-not (Test-Path 'docs/assets/flowlens-agentops-dashboard.png')) { throw 'Missing desktop screenshot' }
if (-not (Test-Path 'docs/assets/flowlens-agentops-mobile.png')) { throw 'Missing mobile screenshot' }
```

Add `.superpowers/`, `frontend/playwright-report/`, `frontend/test-results/`, and generated local benchmark scratch files to `.gitignore`; keep the committed benchmark JSON.

- [ ] **Step 2: Run release audit**

Run: `powershell -ExecutionPolicy Bypass -File scripts/check_flowlens_release.ps1`
Expected: exit 0.

- [ ] **Step 3: Commit**

```powershell
git add scripts/check_flowlens_release.ps1 .gitignore
git commit -m "build(flowlens): add release audit"
```

### Task 7: Final Verification And User Release Gate

- [ ] **Step 1: Run backend verification from a clean environment**

Run Phase 1 and Phase 2 gates plus adjacent regression suites.
Expected: all pass; record exact totals.

- [ ] **Step 2: Run frontend verification**

Run Phase 3 gate and inspect desktop/mobile screenshots.
Expected: all pass.

- [ ] **Step 3: Run Replay Docker and release checks**

```powershell
make flowlens-check
docker compose -f docker/docker-compose.yaml config
docker compose -f docker/docker-compose-flowlens-demo.yaml config
powershell -ExecutionPolicy Bypass -File scripts/check_flowlens_release.ps1
git diff --check
```

Expected: every command exits 0.

- [ ] **Step 4: Run the Connected Docker stack smoke test**

Precondition: `config.yaml`, `extensions_config.json`, `.env`, and `frontend/.env` have been generated using the documented connected setup, and at least one model provider in `config.yaml` has a valid local credential reference. Run:

```powershell
make up
try {
  $health = Invoke-RestMethod http://localhost:2026/health
  if ($health.status -ne "healthy") { throw "Gateway health check failed" }
  $agentops = Invoke-WebRequest http://localhost:2026/agentops -UseBasicParsing
  if ($agentops.StatusCode -ne 200) { throw "AgentOps route returned $($agentops.StatusCode)" }
} finally {
  make down
}
```

Expected: Gateway reports `healthy`, `/agentops` returns `200`, and Compose exits cleanly. This gate is mandatory before describing Connected mode as verified.

- [ ] **Step 5: Inspect repository state**

```powershell
git status --short
git log --oneline --decorate -20
git diff 88759015..HEAD --stat
```

Expected: no uncommitted product files; commit history is reviewable and scoped.

- [ ] **Step 6: Prepare release report and stop**

Report:

- exact backend/frontend/E2E test totals;
- benchmark p95 and environment;
- Docker/Pages build results;
- security scan result;
- implemented files/commits;
- known limitations and roadmap.

Do not tag or push. Ask the user to approve one of: local review, push branch, create PR, or publish `v0.1.0`.
