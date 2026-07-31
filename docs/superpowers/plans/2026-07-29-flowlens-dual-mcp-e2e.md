# FlowLens Dual MCP End-to-End Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` with Inline Execution. Do not dispatch subagents. Do not create Git commits until the user completes Docker acceptance.

**Goal:** Run two authenticated read-only MCP services in isolated DeerFlow Docker development, make a real Agent call both services under the `sqlite-analytics` Skill, and surface the resulting evidence in remote FlowLens AgentOps.

**Architecture:** SQLite Analytics MCP owns a seeded local demonstration dataset and read-only SQL enforcement. FlowLens Inspector MCP owns MCP protocol, scope validation, and orchestration of Gateway AgentOps read APIs. DeerFlow Runtime discovers both over Streamable HTTP, records redacted MCP lifecycle events through RunJournal, and returns results to the model as ToolMessages.

**Tech Stack:** Python 3.12, FastAPI, MCP Python SDK, Pydantic, HTTPX, SQLite, Docker Compose, existing DeerFlow Runtime, Next.js, Vitest, Playwright, Pytest, Ruff.

## Global Constraints

- Work only in `D:\vscode\项目\deer-flow\.worktrees\runlens-agentops` on branch `codex/runlens-agentops`.
- Do not alter or merge the dirty `D:\vscode\项目\deer-flow` main worktree.
- Do not commit, push, or reset any Git changes until user-facing Docker acceptance succeeds.
- MCP services use Streamable HTTP on the Docker-internal network; no public host ports are exposed.
- MCP tools are read-only. Prompt, memory, attachment bodies, credential values, authorization headers, and database URLs never enter tool outputs or AgentOps events.
- Use test-first cycles for production behavior. Configuration and generated database fixtures are verified by integration tests.
- Preserve the existing FlowLens design tokens and Apple-inspired workbench; do not replace actual remote data with fixtures.

---

### Task 1: Create the SQLite Analytics MCP service and seeded data contract

**Files:**
- Create: `backend/packages/sqlite-analytics-mcp/pyproject.toml`
- Create: `backend/packages/sqlite-analytics-mcp/sqlite_analytics_mcp/server.py`
- Create: `backend/packages/sqlite-analytics-mcp/sqlite_analytics_mcp/query_guard.py`
- Create: `backend/packages/sqlite-analytics-mcp/sqlite_analytics_mcp/schemas.py`
- Create: `backend/packages/sqlite-analytics-mcp/sqlite_analytics_mcp/settings.py`
- Create: `backend/packages/sqlite-analytics-mcp/sqlite_analytics_mcp/seed.sql`
- Modify: `backend/pyproject.toml`
- Test: `backend/tests/sqlite_analytics_mcp/test_query_guard.py`
- Test: `backend/tests/sqlite_analytics_mcp/test_server_tools.py`

**Interfaces:**
- `validate_readonly_sql(statement: str) -> str` returns normalized SQL or raises `ReadonlyQueryError`.
- `SQLiteAnalyticsRepository.execute_readonly(statement: str, limit: int) -> QueryResult` enforces SQLite Authorizer and response limits.
- MCP tools are `schema_overview()`, `describe_table(table_name: str)`, and `query_readonly(statement: str, limit: int = 50)`.

- [ ] Write tests that accept `SELECT` and `WITH ... SELECT`, reject `INSERT`, `UPDATE`, `DELETE`, DDL, `ATTACH`, and write PRAGMA, and cap query rows.
- [ ] Run focused tests and verify they fail because the MCP package and guard do not exist.
- [ ] Add the workspace package, direct MCP SDK dependency, deterministic seed schema, query guard, repository, Pydantic result models, and Streamable HTTP server.
- [ ] Run focused tests, then `uv run ruff check packages/sqlite-analytics-mcp tests/sqlite_analytics_mcp` from `backend/`.

### Task 2: Create FlowLens Inspector MCP and secure Gateway client contracts

**Files:**
- Create: `backend/packages/flowlens-inspector-mcp/pyproject.toml`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/server.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/auth.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/gateway_client.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/schemas.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/audit.py`
- Modify: `backend/app/gateway/routers/agentops.py`
- Modify: `backend/app/gateway/routers/thread_runs.py`
- Modify: `backend/app/gateway/auth/platform_tokens.py`
- Test: `backend/tests/flowlens_inspector_mcp/test_auth.py`
- Test: `backend/tests/flowlens_inspector_mcp/test_tools.py`
- Test: `backend/tests/test_agentops_run_lookup_api.py`

**Interfaces:**
- `AccessPrincipal` contains immutable `user_id`, `tenant_id`, `scope`, and `origin_run_id` derived from an RS256 token.
- Inspector MCP tools are `health_check`, `list_runs`, `get_run_diagnostics`, `get_timeline_window`, and `compare_runs`.
- Gateway read endpoints enforce `(tenant_id, user_id, run_id)` and return only the existing redacted AgentOps response models.

- [ ] Write failing tests for scope denial, owner/tenant isolation, opaque unauthorized lookup, redacted diagnostics, timeline pagination, and deterministic run comparison.
- [ ] Run focused tests and verify they fail because the Inspector server and contracts are absent.
- [ ] Implement token verification, required-scope dependency, bounded HTTP client, tool schemas, append-only audit records, and the five read-only tool handlers.
- [ ] Run focused tests and existing AgentOps token/API tests; run Ruff on both new package and changed Gateway modules.

### Task 3: Connect runtime delegation, MCP lifecycle evidence, and the sqlite-analytics Skill

**Files:**
- Modify: `backend/packages/harness/deerflow/mcp/client.py`
- Modify: `backend/packages/harness/deerflow/mcp/tools.py`
- Create: `backend/packages/harness/deerflow/mcp/delegation.py`
- Modify: `backend/packages/harness/deerflow/runtime/diagnostics/emitter.py`
- Modify: `backend/app/gateway/auth/platform_tokens.py`
- Modify: `extensions_config.json`
- Modify: `extensions_config.example.json`
- Create: `skills/public/sqlite-analytics/SKILL.md`
- Create: `skills/public/sqlite-analytics/references/query-policy.md`
- Create: `skills/public/sqlite-analytics/references/report-template.md`
- Create: `skills/public/sqlite-analytics/evals/evals.json`
- Test: `backend/tests/test_mcp_delegation.py`
- Test: `backend/tests/test_mcp_diagnostics.py`
- Test: `backend/tests/test_lead_agent_skills.py`
- Test: `backend/tests/test_skills_validation.py`

**Interfaces:**
- `RuntimeDelegationProvider.get_headers(runtime, server_name) -> dict[str, str]` creates a short-lived scoped bearer header without exposing it to model-visible state.
- Runtime MCP events include `mcp.discovery`, `mcp.call.start`, `mcp.call.end`, and `mcp.call.error`; metadata contains only server, tool, transport, result status, error category, duration, span, and parent span.
- `sqlite-analytics` Skill instructs schema-first, minimum-query, read-only, and four-section reporting behavior.

- [ ] Write failing tests for per-run delegation headers, redacted events, exact MCP call/error counts, Skill validation, and disabling the Skill when not selected.
- [ ] Run the focused tests and verify they fail because runtime delegation and the new Skill do not exist.
- [ ] Implement header injection for HTTP MCP tools, event emission around discovery and calls, Diagnostics rules for scope denial, SQLite read-only denial, unavailable service, and timeout.
- [ ] Add Skill files and tests; confirm the agent can load the Skill without placing its full contents in every model turn.
- [ ] Run focused regression tests plus existing MCP/Skill/AgentOps tests and Ruff.

### Task 4: Add isolated Docker topology and real AgentOps data presentation

**Files:**
- Create: `backend/Dockerfile.mcp`
- Create: `docker/sqlite-analytics-mcp-entrypoint.sh`
- Create: `docker/flowlens-inspector-mcp-entrypoint.sh`
- Modify: `docker/docker-compose-dev.yaml`
- Modify: `.env.example`
- Create: `scripts/generate_flowlens_mcp_keys.py`
- Create: `scripts/verify_flowlens-dual-mcp.ps1`
- Modify: `frontend/src/components/agentops/agentops-workspace.tsx`
- Modify: `frontend/src/components/agentops/trace-waterfall.tsx`
- Test: `frontend/tests/e2e/agentops-real-mcp.spec.ts`
- Test: `backend/tests/integration/test_dual_mcp_health.py`

**Interfaces:**
- Compose services `sqlite-analytics-mcp` and `flowlens-inspector-mcp` expose only internal health endpoints and join `deer-flow-dev`.
- `scripts/verify_flowlens-dual-mcp.ps1` exits nonzero if any required service health endpoint or AgentOps API contract is unavailable.
- Remote AgentOps renders actual Run source, MCP phase events, tool metadata, metrics, root cause evidence, and event detail without fixture substitution.

- [ ] Write failing integration tests for service health, internal-only service reachability, enabled HTTP MCP configuration, real Run retrieval, and no horizontal overflow on desktop/tablet/mobile.
- [ ] Run tests and verify they fail because Compose services and verification commands do not exist.
- [ ] Implement Docker images, Compose services, generated local-only key material, environment validation, health checks, and source-mounted configuration.
- [ ] Add only the front-end adjustments required to distinguish actual MCP evidence from generic tool rows while preserving the existing design system.
- [ ] Run focused backend/frontend tests, frontend check, and headless responsive E2E.

### Task 5: Execute isolated Docker acceptance and create the teaching runbook

**Files:**
- Create: `docs/flowlens-dual-mcp-test-runbook.md`
- Create: `docs/assets/flowlens-dual-mcp-success.png`
- Create: `docs/assets/flowlens-dual-mcp-denial.png`
- Modify: `README.md`
- Test: `backend/tests/integration/test_dual_mcp_e2e.py`

**Interfaces:**
- The runbook has one command block and one expected observable result for each of: health, discovery, SQLite success, Skill trigger, SQLite denial, Inspector query, authorization denial, Memory run, Subagent run, AgentOps export, and shutdown.
- Every manual step includes the expected `thread_id`, `run_id`, Timeline phase, Metrics change, and Diagnostics evidence to inspect.

- [ ] Write an integration test that uses the MCP client against running services for a successful read-only query and a rejected write statement.
- [ ] Run it to confirm it fails until the Docker topology is available.
- [ ] Start the isolated Compose project from the worktree, create a fresh local identity, run real Agent prompts, and capture evidence without exposing credentials.
- [ ] Add the runbook and screenshots from fresh runs; ensure claims say local end-to-end validation and controlled fault injection.
- [ ] Run full selected backend tests, `pnpm.cmd check`, frontend unit tests, AgentOps E2E, Docker health script, and the manual teaching sequence with the user.

## Final Acceptance Gate

- Do not commit or push. Leave all changed files visible in `git status` for user review.
- Keep the isolated DeerFlow environment running only after the user reaches the manual testing stage.
- Report exact commands, test counts, known limitations, container status, URLs, and the next user action before requesting Git approval.
