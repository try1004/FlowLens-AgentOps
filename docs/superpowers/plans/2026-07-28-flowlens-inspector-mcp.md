# FlowLens Inspector MCP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an authenticated, tenant-aware Streamable HTTP MCP service that lets DeerFlow agents inspect FlowLens runs through five read-only tools and a real incident-response Skill.

**Architecture:** Keep Gateway as the owner of AgentOps query authorization and expose FlowLens Inspector as a separate FastMCP resource server. DeerFlow discovers tools with a service credential, exchanges runtime identity for a short-lived delegated JWT at tool-call time, and forwards that JWT through MCP to Gateway; client-side RunJournal events and server-side audit records make the entire call observable.

**Tech Stack:** Python 3.12, FastMCP/MCP Python SDK 1.27+, Streamable HTTP, FastAPI, PyJWT with RSA/JWKS, Pydantic 2, HTTPX, Tenacity, SQLAlchemy/Alembic, Redis, Prometheus client, Pytest, Ruff, Docker Compose

## Global Constraints

- Public product naming remains `FlowLens AgentOps`; the MCP service is `FlowLens Inspector MCP`.
- The five MCP tools are read-only and must never mutate Run, Timeline, Checkpoint, Memory, Prompt, or historical events.
- Tool results never include complete prompts, memory text, attachment bodies, credentials, cookies, authorization headers, or database URLs.
- Core diagnostics and run comparison are deterministic; no MCP tool invokes an LLM.
- Streamable HTTP is the primary transport; `stdio` is not the acceptance path.
- Access tokens use `RS256`, `kid`, JWKS, `iss`, `aud`, `sub`, `tenant_id`, `scope`, `iat`, `exp`, `jti`, and `ver`.
- Delegated access tokens default to 300 seconds and are refreshed before expiry.
- MCP and Gateway both verify the token; Gateway always performs final Run owner and tenant checks.
- Timeline pages default to 20 and cap at 100 MCP items even though the model plan is not cost-constrained.
- HTTP connection timeout is 2 seconds and total MCP tool timeout is capped at 12 seconds.
- Only idempotent dependency failures are retried, at most twice, with backoff and jitter.
- Local mode uses SQLite and an in-memory limiter; enterprise verification uses PostgreSQL and Redis.
- Every behavior change follows RED, GREEN, focused regression, Ruff, then an independently reviewable commit.
- Performance and test-count claims are published only from fresh command output.
- Execution uses Inline Execution with a user-facing checkpoint after each of the four stages; do not dispatch one subagent per task.

---

## File Structure

### New MCP package

- Create: `backend/packages/flowlens-inspector-mcp/pyproject.toml`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/__init__.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/__main__.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/settings.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/schemas.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/server.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/gateway_client.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/comparison.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/resilience.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/audit.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/telemetry.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/auth/__init__.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/auth/principal.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/auth/verifier.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/auth/scopes.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/tools/__init__.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/tools/health.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/tools/runs.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/tools/diagnostics.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/tools/timeline.py`
- Create: `backend/packages/flowlens-inspector-mcp/flowlens_inspector_mcp/tools/comparison.py`

### Gateway, persistence, and runtime integration

- Modify: `backend/pyproject.toml`
- Modify: `backend/app/gateway/app.py`
- Modify: `backend/app/gateway/auth/models.py`
- Modify: `backend/app/gateway/auth_middleware.py`
- Modify: `backend/app/gateway/authz.py`
- Create: `backend/app/gateway/auth/platform_tokens.py`
- Create: `backend/app/gateway/routers/mcp_tokens.py`
- Modify: `backend/app/gateway/routers/agentops.py`
- Modify: `backend/app/gateway/routers/thread_runs.py`
- Modify: `backend/app/gateway/services.py`
- Modify: `backend/packages/harness/deerflow/config/extensions_config.py`
- Modify: `backend/packages/harness/deerflow/config/app_config.py`
- Create: `backend/packages/harness/deerflow/mcp/delegation.py`
- Modify: `backend/packages/harness/deerflow/mcp/tools.py`
- Modify: `backend/packages/harness/deerflow/mcp/oauth.py`
- Modify: `backend/packages/harness/deerflow/runtime/user_context.py`
- Modify: `backend/packages/harness/deerflow/runtime/runs/manager.py`
- Modify: `backend/packages/harness/deerflow/runtime/runs/store/base.py`
- Modify: `backend/packages/harness/deerflow/runtime/runs/store/memory.py`
- Modify: `backend/packages/harness/deerflow/persistence/run/model.py`
- Modify: `backend/packages/harness/deerflow/persistence/run/sql.py`
- Modify: `backend/packages/harness/deerflow/persistence/user/model.py`
- Modify: `backend/app/gateway/auth/repositories/sqlite.py`
- Create: `backend/packages/harness/deerflow/persistence/mcp_audit/__init__.py`
- Create: `backend/packages/harness/deerflow/persistence/mcp_audit/model.py`
- Create: `backend/packages/harness/deerflow/persistence/mcp_audit/sql.py`
- Modify: `backend/packages/harness/deerflow/persistence/models/__init__.py`
- Create: `backend/packages/harness/deerflow/persistence/migrations/versions/20260728_0001_flowlens_mcp_tenant.py`
- Create: `backend/packages/harness/deerflow/persistence/migrations/versions/20260728_0002_flowlens_mcp_audit.py`

### Skill, deployment, tests, and documentation

- Create: `skills/public/flowlens-incident-response/SKILL.md`
- Create: `skills/public/flowlens-incident-response/references/diagnostic-playbook.md`
- Create: `skills/public/flowlens-incident-response/references/output-format.md`
- Create: `skills/public/flowlens-incident-response/evals/trigger_eval_set.json`
- Create: `skills/public/flowlens-incident-response/evals/evals.json`
- Create: `backend/Dockerfile.mcp`
- Modify: `docker/docker-compose-dev.yaml`
- Modify: `docker/docker-compose.yaml`
- Create: `docker/docker-compose-flowlens-mcp-enterprise.yaml`
- Modify: `docker/nginx/nginx.conf`
- Modify: `.env.example`
- Modify: `extensions_config.example.json`
- Modify: `extensions_config.json`
- Create: `backend/scripts/generate_mcp_keys.py`
- Create: `backend/scripts/migrate_flowlens_mcp.py`
- Create: `backend/scripts/seed_agentops_runs.py`
- Create: `backend/scripts/benchmark_inspector_mcp.py`
- Create: `scripts/verify_flowlens_mcp.ps1`
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Create: `docs/flowlens-inspector-mcp.md`
- Create: `backend/tests/flowlens_inspector_mcp/` test package and focused test modules named in the tasks below.

Command convention: run `uv run ...` and Ruff commands from `backend/`; run `git ...`, Docker Compose, and PowerShell script commands from the repository root.

---

## Stage 1: Identity, Persistence, And Gateway Contracts

### Task 1: Persist Tenant-Aware User And Run Identity

**Files:**
- Modify: `backend/app/gateway/auth/models.py:User`
- Modify: `backend/packages/harness/deerflow/persistence/user/model.py:UserRow`
- Modify: `backend/app/gateway/auth/repositories/sqlite.py`
- Modify: `backend/packages/harness/deerflow/runtime/user_context.py`
- Modify: `backend/packages/harness/deerflow/runtime/runs/manager.py:RunRecord`
- Modify: `backend/packages/harness/deerflow/runtime/runs/store/base.py`
- Modify: `backend/packages/harness/deerflow/runtime/runs/store/memory.py`
- Modify: `backend/packages/harness/deerflow/persistence/run/model.py:RunRow`
- Modify: `backend/packages/harness/deerflow/persistence/run/sql.py:RunRepository`
- Modify: `backend/app/gateway/services.py:inject_authenticated_user_context`
- Create: `backend/packages/harness/deerflow/persistence/migrations/versions/20260728_0001_flowlens_mcp_tenant.py`
- Create: `backend/tests/test_tenant_run_isolation.py`
- Modify: `backend/tests/test_run_repository.py`
- Modify: `backend/tests/test_auth.py`

**Interfaces:**
- Produces: `DEFAULT_TENANT_ID = "default"`.
- Produces: `get_effective_tenant_id() -> str`.
- Produces: `resolve_runtime_tenant_id(runtime: object | None) -> str`.
- Extends: `User.tenant_id: str`, `RunRecord.user_id: str`, and `RunRecord.tenant_id: str`.
- Extends: RunStore read methods with keyword-only `tenant_id`.
- Invariant: authorized Run lookup always matches `(tenant_id, user_id, run_id)`.

- [ ] **Step 1: Write failing tenant isolation tests**

```python
@pytest.mark.anyio
async def test_run_repository_requires_matching_tenant_and_user(session_factory):
    repo = RunRepository(session_factory)
    await repo.put("run-a", thread_id="thread-a", user_id="user-a", tenant_id="tenant-a")

    assert await repo.get("run-a", user_id="user-a", tenant_id="tenant-a") is not None
    assert await repo.get("run-a", user_id="user-a", tenant_id="tenant-b") is None
    assert await repo.get("run-a", user_id="user-b", tenant_id="tenant-a") is None


def test_authenticated_context_includes_server_owned_tenant():
    config: dict = {}
    request = SimpleNamespace(
        state=SimpleNamespace(user=SimpleNamespace(id="user-a", tenant_id="tenant-a", system_role="user"))
    )
    inject_authenticated_user_context(config, request)
    assert config["context"]["user_id"] == "user-a"
    assert config["context"]["tenant_id"] == "tenant-a"
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest tests/test_tenant_run_isolation.py tests/test_run_repository.py tests/test_auth.py -q
```

Expected: fail because `tenant_id` fields and repository parameters do not exist.

- [ ] **Step 3: Add tenant identity helpers and persisted fields**

Implement the shared defaults:

```python
DEFAULT_TENANT_ID: Final[str] = "default"


def get_effective_tenant_id() -> str:
    user = get_current_user()
    value = getattr(user, "tenant_id", None) if user is not None else None
    return str(value or DEFAULT_TENANT_ID)


def resolve_runtime_tenant_id(runtime: object | None) -> str:
    context = getattr(runtime, "context", None)
    if isinstance(context, dict) and context.get("tenant_id"):
        return str(context["tenant_id"])
    return get_effective_tenant_id()
```

Add `tenant_id` to `User`, `UserRow`, `RunRow`, and `RunRecord`. New users and legacy rows default to `"default"`.

Capture immutable ownership when RunManager creates a record and include it in every persistence payload:

```python
record = RunRecord(
    ...,
    user_id=get_effective_user_id(),
    tenant_id=get_effective_tenant_id(),
)
```

- [ ] **Step 4: Enforce tenant and owner filters in stores**

Update `RunRepository.get`, `list_by_thread`, and `list_recent` so a non-admin read includes both:

```python
stmt = stmt.where(
    RunRow.tenant_id == resolved_tenant_id,
    RunRow.user_id == resolved_user_id,
)
```

Update `MemoryRunStore` and in-memory `RunManager.get` with the same semantics. Explicit `user_id=None, tenant_id=None` remains the migration/admin bypass; no ordinary request may use it.

- [ ] **Step 5: Add the idempotent schema migration**

The Alembic upgrade must:

1. Add `users.tenant_id` and `runs.tenant_id` with server default `"default"` when absent.
2. Backfill null values.
3. Make both columns non-null.
4. Add `ix_runs_tenant_user_created` over `(tenant_id, user_id, created_at)`.
5. Skip an operation when inspection shows the column/index already exists, because local `create_all()` may have created the current schema.

- [ ] **Step 6: Verify GREEN and isolation regressions**

Run:

```powershell
uv run pytest tests/test_tenant_run_isolation.py tests/test_run_repository.py tests/test_auth.py tests/test_agentops_runs_api.py tests/test_migration_user_isolation.py -q
uv run ruff check app/gateway/auth app/gateway/services.py packages/harness/deerflow/runtime/user_context.py packages/harness/deerflow/runtime/runs packages/harness/deerflow/persistence
```

Expected: all selected tests pass and Ruff reports no errors.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/gateway/auth backend/app/gateway/services.py backend/packages/harness/deerflow/runtime backend/packages/harness/deerflow/persistence backend/tests/test_tenant_run_isolation.py backend/tests/test_run_repository.py backend/tests/test_auth.py
git commit -m "feat(agentops): add tenant-aware run identity"
```

### Task 2: Issue And Verify Scoped MCP Delegation Tokens

**Files:**
- Create: `backend/app/gateway/auth/platform_tokens.py`
- Create: `backend/app/gateway/routers/mcp_tokens.py`
- Modify: `backend/app/gateway/auth_middleware.py`
- Modify: `backend/app/gateway/authz.py`
- Modify: `backend/app/gateway/app.py`
- Create: `backend/tests/test_mcp_platform_tokens.py`
- Create: `backend/tests/test_mcp_bearer_auth.py`

**Interfaces:**
- Produces: `PlatformTokenSettings.from_env()`.
- Produces: `PlatformTokenClaims`.
- Produces: `PlatformTokenIssuer.issue_service_token(...)`.
- Produces: `PlatformTokenIssuer.issue_delegated_token(...)`.
- Produces: `verify_platform_token(token: str) -> PlatformTokenClaims`.
- Produces: `GET /.well-known/jwks.json`.
- Produces: `POST /api/v1/auth/mcp/token`.

- [ ] **Step 1: Write failing token and Bearer authentication tests**

```python
def test_delegated_token_contains_required_claims(rsa_settings):
    token = PlatformTokenIssuer(rsa_settings).issue_delegated_token(
        user_id="user-a",
        tenant_id="tenant-a",
        token_version=3,
        origin_run_id="run-origin",
    )
    claims = verify_platform_token(token, rsa_settings)
    assert claims.sub == "user-a"
    assert claims.tenant_id == "tenant-a"
    assert claims.aud == "flowlens-platform"
    assert "agentops.timeline.read" in claims.scope
    assert claims.ver == 3


def test_gateway_accepts_platform_bearer_and_rejects_wrong_audience(client, delegated_token):
    assert client.get("/api/agentops/runs", headers={"Authorization": f"Bearer {delegated_token}"}).status_code == 200
    assert client.get("/api/agentops/runs", headers={"Authorization": "Bearer wrong-aud-token"}).status_code == 401
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
uv run pytest tests/test_mcp_platform_tokens.py tests/test_mcp_bearer_auth.py -q
```

Expected: fail because platform token modules and Bearer authentication are absent.

- [ ] **Step 3: Implement RS256 claims, issuer, verifier, and JWKS**

Use immutable claims:

```python
class PlatformTokenClaims(BaseModel):
    iss: str
    sub: str
    tenant_id: str
    aud: str | list[str]
    scope: list[str]
    origin_run_id: str | None = None
    azp: str
    jti: str
    iat: datetime
    exp: datetime
    ver: int
```

Read keys and identifiers from `FLOWLENS_MCP_JWT_PRIVATE_KEY_PATH`, `FLOWLENS_MCP_JWT_PUBLIC_KEY_PATH`, `FLOWLENS_MCP_JWT_KID`, `FLOWLENS_MCP_ISSUER`, and `FLOWLENS_MCP_AUDIENCE`. Reject missing key material at startup when MCP is enabled.

- [ ] **Step 4: Implement the service and delegation grants**

`POST /api/v1/auth/mcp/token` accepts form data:

- `grant_type=client_credentials`: issue only `agentops.tools.discover`.
- `grant_type=urn:deerflow:params:oauth:grant-type:runtime-delegation`: require `subject_user_id` and `origin_run_id`, load the user from the repository, derive `tenant_id` and `ver` from that row, and issue the five read scopes.

Authenticate `client_id` and `client_secret` with `hmac.compare_digest`; never echo the secret.

- [ ] **Step 5: Extend Gateway middleware without weakening cookie auth**

Authentication order:

1. Valid internal token.
2. Valid `Authorization: Bearer` platform token.
3. Existing cookie JWT.
4. Otherwise `401`.

Map delegated AgentOps scopes to Gateway `runs:read`, retain the full scope set on `request.state.platform_scopes`, load the real User row, and reject a stale `ver`.

- [ ] **Step 6: Verify GREEN and existing auth regressions**

Run:

```powershell
uv run pytest tests/test_mcp_platform_tokens.py tests/test_mcp_bearer_auth.py tests/test_auth_middleware.py tests/test_auth.py tests/test_auth_errors.py tests/test_internal_auth.py -q
uv run ruff check app/gateway/auth app/gateway/auth_middleware.py app/gateway/authz.py app/gateway/routers/mcp_tokens.py
```

Expected: new Bearer cases and all existing cookie/internal-token cases pass.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/gateway/auth backend/app/gateway/auth_middleware.py backend/app/gateway/authz.py backend/app/gateway/routers/mcp_tokens.py backend/app/gateway/app.py backend/tests/test_mcp_platform_tokens.py backend/tests/test_mcp_bearer_auth.py
git commit -m "feat(auth): issue scoped MCP delegation tokens"
```

### Task 3: Stabilize Gateway Query Contracts For MCP

**Files:**
- Modify: `backend/app/gateway/routers/agentops.py`
- Modify: `backend/app/gateway/routers/thread_runs.py`
- Modify: `backend/packages/harness/deerflow/runtime/runs/store/base.py`
- Modify: `backend/packages/harness/deerflow/runtime/runs/store/memory.py`
- Modify: `backend/packages/harness/deerflow/persistence/run/sql.py`
- Modify: `backend/packages/harness/deerflow/runtime/runs/manager.py`
- Modify: `backend/tests/test_agentops_runs_api.py`
- Modify: `backend/tests/test_thread_run_diagnostics_api.py`
- Create: `backend/tests/test_agentops_run_lookup_api.py`

**Interfaces:**
- Extends: `GET /api/agentops/runs` with optional `thread_id`.
- Produces: `GET /api/agentops/runs/{run_id}`.
- Preserves: existing thread-scoped Timeline and Diagnostics endpoints.
- Invariant: inaccessible and nonexistent runs both return `404`.

- [ ] **Step 1: Add failing API contract tests**

```python
def test_list_runs_filters_by_thread_and_tenant(client, token):
    response = client.get(
        "/api/agentops/runs?thread_id=thread-a&limit=20",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert {item["thread_id"] for item in response.json()["items"]} == {"thread-a"}


def test_run_lookup_hides_cross_tenant_run(client, tenant_a_token):
    response = client.get(
        "/api/agentops/runs/run-owned-by-tenant-b",
        headers={"Authorization": f"Bearer {tenant_a_token}"},
    )
    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
uv run pytest tests/test_agentops_runs_api.py tests/test_agentops_run_lookup_api.py tests/test_thread_run_diagnostics_api.py -q
```

Expected: fail because `thread_id` filtering, run lookup, and tenant-aware route calls are missing.

- [ ] **Step 3: Add thread filtering to RunStore and run index**

Extend `list_recent` with `thread_id: str | None`. Apply the condition before cursor ordering:

```python
if thread_id is not None:
    stmt = stmt.where(RunRow.thread_id == thread_id)
```

Keep the existing `(created_at DESC, run_id DESC)` cursor contract.

- [ ] **Step 4: Add the owner-safe Run lookup endpoint**

Return only the fields needed by MCP:

```json
{
  "run_id": "run-a",
  "thread_id": "thread-a",
  "status": "error",
  "created_at": "...",
  "updated_at": "...",
  "model_name": "...",
  "total_tokens": 120,
  "llm_call_count": 2,
  "message_count": 4
}
```

Resolve the current `User.tenant_id`, call `RunManager.get(run_id, user_id=..., tenant_id=...)`, and return the same `404` for absent or unauthorized data.

- [ ] **Step 5: Verify GREEN and FlowLens regressions**

Run:

```powershell
uv run pytest tests/test_agentops_runs_api.py tests/test_agentops_run_lookup_api.py tests/test_thread_run_diagnostics_api.py tests/test_run_repository.py tests/test_tenant_run_isolation.py -q
uv run ruff check app/gateway/routers/agentops.py app/gateway/routers/thread_runs.py packages/harness/deerflow/runtime/runs packages/harness/deerflow/persistence/run
```

Expected: all selected tests pass.

- [ ] **Step 6: Commit and report Stage 1**

```powershell
git add backend/app/gateway/routers/agentops.py backend/app/gateway/routers/thread_runs.py backend/packages/harness/deerflow/runtime/runs backend/packages/harness/deerflow/persistence/run backend/tests/test_agentops_runs_api.py backend/tests/test_agentops_run_lookup_api.py backend/tests/test_thread_run_diagnostics_api.py
git commit -m "feat(agentops): expose MCP-safe run query contracts"
```

Stage 1 report must show the token claims test, cross-tenant `404`, and exact Gateway API response before Stage 2 begins.

---

## Stage 2: MCP Server And DeerFlow Client Integration

### Task 4: Create The Authenticated Streamable HTTP MCP Foundation

**Files:**
- Modify: `backend/pyproject.toml`
- Create: `backend/packages/flowlens-inspector-mcp/pyproject.toml`
- Create: package files under `flowlens_inspector_mcp/`
- Create: `backend/tests/flowlens_inspector_mcp/test_settings.py`
- Create: `backend/tests/flowlens_inspector_mcp/test_auth.py`
- Create: `backend/tests/flowlens_inspector_mcp/test_server_contract.py`

**Interfaces:**
- Produces: `InspectorSettings.from_env()`.
- Produces: `JwtTokenVerifier.verify_token(token: str) -> AccessToken | None`.
- Produces: `require_scope(scope: str) -> AccessPrincipal`.
- Produces: `create_mcp_server(settings, gateway_client, executor) -> FastMCP`.
- Produces: `create_app(settings: InspectorSettings | None = None) -> Starlette`.
- Produces: `/mcp`, `/health/live`, `/health/ready`, `/metrics`, and protected-resource metadata.

- [ ] **Step 1: Write failing package and authentication tests**

```python
@pytest.mark.anyio
async def test_token_verifier_returns_sdk_access_token(valid_jwt, verifier):
    token = await verifier.verify_token(valid_jwt)
    assert token is not None
    assert token.client_id == "user-a"
    assert "agentops.runs.read" in token.scopes


@pytest.mark.anyio
async def test_list_tools_exposes_exact_public_contract(mcp_client):
    result = await mcp_client.list_tools()
    assert {tool.name for tool in result.tools} == {
        "health_check",
        "list_runs",
        "get_run_diagnostics",
        "get_timeline_window",
        "compare_runs",
    }
```

- [ ] **Step 2: Add transport-security rejection cases**

```python
@pytest.mark.anyio
async def test_streamable_http_rejects_unknown_origin(asgi_client):
    response = await asgi_client.post(
        "/mcp",
        headers={"Origin": "https://attacker.example", "Host": "localhost:8010"},
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    )
    assert response.status_code in {400, 403}


@pytest.mark.anyio
async def test_streamable_http_rejects_unknown_host(asgi_client):
    response = await asgi_client.post(
        "/mcp",
        headers={"Origin": "http://localhost:2026", "Host": "attacker.example"},
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    )
    assert response.status_code in {400, 403}
```

- [ ] **Step 3: Run tests to verify RED**

Run:

```powershell
uv run pytest tests/flowlens_inspector_mcp/test_settings.py tests/flowlens_inspector_mcp/test_auth.py tests/flowlens_inspector_mcp/test_server_contract.py -q
```

Expected: fail because the workspace package is absent.

- [ ] **Step 4: Register the workspace package and direct dependencies**

Add `packages/flowlens-inspector-mcp` to the uv workspace and add a workspace source. The package declares direct dependencies on:

```toml
dependencies = [
  "deerflow-harness",
  "mcp>=1.27,<2",
  "httpx>=0.28",
  "pydantic>=2.12",
  "pyjwt[crypto]>=2.9",
  "tenacity>=9",
  "prometheus-client>=0.21",
  "redis>=5",
  "sqlalchemy[asyncio]>=2,<3",
  "uvicorn[standard]>=0.34",
]
```

- [ ] **Step 5: Implement settings, verifier, principal, and scopes**

The verifier validates RSA signature, `kid`, issuer, audience, expiry, and required claim types, then returns:

```python
AccessToken(
    token=raw_token,
    client_id=claims.sub,
    scopes=claims.scope,
    expires_at=int(claims.exp.timestamp()),
    resource=settings.resource_url,
)
```

`require_scope` reads `get_access_token()`, raises a typed authorization error when missing, and never accepts a user ID from tool arguments.

- [ ] **Step 6: Build the ASGI service and health surfaces**

Configure FastMCP with `stateless_http=False`, `streamable_http_path="/mcp"`, `TokenVerifier`, `AuthSettings`, and a strict `TransportSecuritySettings` Origin/Host allowlist. Bind each issued MCP Session ID to the verified `AccessToken.client_id` and reject a session reused under another principal. Mount the FastMCP Starlette application with live, ready, metrics, and protected-resource routes.

- [ ] **Step 7: Verify GREEN and contract stability**

Run:

```powershell
uv run pytest tests/flowlens_inspector_mcp/test_settings.py tests/flowlens_inspector_mcp/test_auth.py tests/flowlens_inspector_mcp/test_server_contract.py -q
uv run ruff check packages/flowlens-inspector-mcp tests/flowlens_inspector_mcp
```

Expected: exact five-tool contract, valid authentication, and health routes pass.

- [ ] **Step 8: Commit**

```powershell
git add backend/pyproject.toml backend/packages/flowlens-inspector-mcp backend/tests/flowlens_inspector_mcp
git commit -m "feat(mcp): add authenticated FlowLens inspector service"
```

### Task 5: Implement The Five Read-Only Inspector Tools

**Files:**
- Create/Modify: `flowlens_inspector_mcp/schemas.py`
- Create/Modify: `flowlens_inspector_mcp/gateway_client.py`
- Create/Modify: `flowlens_inspector_mcp/comparison.py`
- Create/Modify: all modules under `flowlens_inspector_mcp/tools/`
- Create: `backend/tests/flowlens_inspector_mcp/test_gateway_client.py`
- Create: `backend/tests/flowlens_inspector_mcp/test_tools.py`
- Create: `backend/tests/flowlens_inspector_mcp/test_comparison.py`

**Interfaces:**
- Produces: versioned Pydantic inputs and outputs with `schema_version`, `request_id`, and `generated_at`.
- Produces: `GatewayClient` read methods that forward the original delegated Bearer token.
- Produces: `build_run_comparison(base, candidate) -> RunComparisonResponse`.
- Invariant: tool argument models contain no `user_id`, `tenant_id`, credential, or unrestricted page size.

The concrete Gateway client surface is:

```python
class GatewayClient:
    async def health(self, *, token: str) -> GatewayHealth: ...
    async def list_runs(self, *, token: str, query: RunListInput) -> RunListResponse: ...
    async def get_run(self, *, token: str, run_id: str) -> RunSummary: ...
    async def get_diagnostics(self, *, token: str, run: RunSummary) -> DiagnosticsResponse: ...
    async def get_timeline(self, *, token: str, run: RunSummary, query: TimelineWindowInput) -> TimelineWindowResponse: ...
```

- [ ] **Step 1: Write failing tool behavior tests**

```python
@pytest.mark.anyio
async def test_timeline_caps_limit_and_forwards_scope(tool_harness):
    result = await tool_harness.call(
        "get_timeline_window",
        {"run_id": "run-a", "limit": 500},
        scopes=["agentops.timeline.read"],
    )
    assert result.isError is True


@pytest.mark.anyio
async def test_compare_runs_is_deterministic(tool_harness):
    first = await tool_harness.call("compare_runs", {"base_run_id": "run-a", "candidate_run_id": "run-b"})
    second = await tool_harness.call("compare_runs", {"base_run_id": "run-a", "candidate_run_id": "run-b"})
    assert first.structuredContent == second.structuredContent
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
uv run pytest tests/flowlens_inspector_mcp/test_gateway_client.py tests/flowlens_inspector_mcp/test_tools.py tests/flowlens_inspector_mcp/test_comparison.py -q
```

Expected: fail because Gateway client methods and tool implementations are absent.

- [ ] **Step 3: Implement bounded schemas and Gateway calls**

Use opaque cursor strings and constrained limits:

```python
class TimelineWindowInput(BaseModel):
    run_id: str = Field(min_length=1, max_length=64)
    phase: list[TimelinePhase] | None = None
    after_seq: int | None = Field(default=None, ge=0)
    limit: int = Field(default=20, ge=1, le=100)
```

Every run-specific call first resolves `GET /api/agentops/runs/{run_id}` to obtain the authorized `thread_id`, then calls the existing thread-scoped Timeline or Diagnostics endpoint with the same Bearer token.

- [ ] **Step 4: Implement tool-specific scopes**

Register:

```python
TOOL_SCOPES = {
    "health_check": "agentops.health.read",
    "list_runs": "agentops.runs.read",
    "get_run_diagnostics": "agentops.diagnostics.read",
    "get_timeline_window": "agentops.timeline.read",
    "compare_runs": "agentops.runs.compare",
}
```

Do not fetch Gateway data until the scope check passes.

- [ ] **Step 5: Implement deterministic comparison and partial responses**

Compare duration, tokens, LLM calls, tool calls/errors, subagents, MCP, Memory, rollbacks, status, and attribution. If one optional diagnostics section is unavailable, return `status="partial"`, explicit available/missing sections, and `retryable`; never fill missing values with invented evidence.

- [ ] **Step 6: Verify GREEN, redaction, and contract tests**

Run:

```powershell
uv run pytest tests/flowlens_inspector_mcp/test_gateway_client.py tests/flowlens_inspector_mcp/test_tools.py tests/flowlens_inspector_mcp/test_comparison.py tests/test_flowlens_redaction.py -q
uv run ruff check packages/flowlens-inspector-mcp tests/flowlens_inspector_mcp
```

Expected: all five tools pass; no response fixture contains prompt, memory, Authorization, cookie, or secret fields.

- [ ] **Step 7: Commit**

```powershell
git add backend/packages/flowlens-inspector-mcp backend/tests/flowlens_inspector_mcp
git commit -m "feat(mcp): add FlowLens diagnostic tools"
```

### Task 6: Inject Runtime-Delegated Tokens Into MCP Tool Calls

**Files:**
- Modify: `backend/packages/harness/deerflow/config/extensions_config.py`
- Create: `backend/packages/harness/deerflow/mcp/delegation.py`
- Modify: `backend/packages/harness/deerflow/mcp/tools.py`
- Modify: `backend/packages/harness/deerflow/mcp/oauth.py`
- Modify: `backend/app/gateway/services.py`
- Create: `backend/tests/test_mcp_delegation.py`
- Modify: `backend/tests/test_mcp_custom_interceptors.py`
- Modify: `backend/tests/test_mcp_diagnostics.py`

**Interfaces:**
- Produces: `McpDelegatedAuthConfig`.
- Produces: `DelegatedTokenManager.get_authorization_header(server_name, runtime) -> str`.
- Produces: `build_delegated_auth_interceptor(config)`.
- Preserves: service OAuth header for initial `initialize`/`tools/list`.
- Overrides: service header with delegated user header only for `tools/call`.
- Produces: runtime-visible tool names prefixed as `flowlens_inspector_<tool_name>` by the existing multi-server client.

- [ ] **Step 1: Write failing runtime delegation tests**

```python
@pytest.mark.anyio
async def test_delegation_uses_server_injected_runtime_identity(manager, runtime):
    runtime.context.update({
        "user_id": "user-a",
        "tenant_id": "tenant-a",
        "run_id": "run-origin",
    })
    header = await manager.get_authorization_header("flowlens-inspector", runtime)
    assert header.startswith("Bearer ")
    assert manager.last_request["subject_user_id"] == "user-a"
    assert manager.last_request["origin_run_id"] == "run-origin"


@pytest.mark.anyio
async def test_delegation_never_records_token_in_mcp_events(recorder, interceptor):
    await invoke_interceptor(interceptor, recorder)
    assert "Bearer " not in json.dumps(recorder.events)
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
uv run pytest tests/test_mcp_delegation.py tests/test_mcp_custom_interceptors.py tests/test_mcp_diagnostics.py -q
```

Expected: fail because delegated auth config and interceptor are absent.

- [ ] **Step 3: Add delegated auth configuration**

Add an optional per-server object:

```python
class McpDelegatedAuthConfig(BaseModel):
    enabled: bool = True
    token_url: str
    client_id: str
    client_secret: str
    audience: str = "flowlens-platform"
    refresh_skew_seconds: int = 60
```

Environment placeholders continue to resolve through `ExtensionsConfig.resolve_env_variables`; UI masking treats `client_secret` as sensitive.

- [ ] **Step 4: Implement per-user/run token acquisition and caching**

Cache by:

```text
(server_name, user_id, tenant_id, origin_run_id)
```

Use an `asyncio.Lock` per cache key. Post the runtime-delegation grant to Gateway and refresh before expiry. Require `user_id`, `tenant_id`, and `run_id` from server-owned Runtime Context; do not fall back to model arguments.

- [ ] **Step 5: Compose interceptor order and diagnostics**

The service OAuth interceptor supplies startup discovery credentials. The delegated interceptor runs inside it and replaces `Authorization` for tool calls. Emit only:

```text
mcp.delegation.refresh
mcp.delegation.error
```

with server name, grant type, duration, status, and exception class. Existing RunJournal tool callbacks continue producing `mcp.tool.start/end/error`.

- [ ] **Step 6: Verify GREEN and a real adapter call**

Run:

```powershell
uv run pytest tests/test_mcp_delegation.py tests/test_mcp_custom_interceptors.py tests/test_mcp_oauth.py tests/test_mcp_diagnostics.py tests/test_mcp_client_config.py -q
uv run ruff check packages/harness/deerflow/mcp packages/harness/deerflow/config/extensions_config.py app/gateway/services.py
```

Expected: service discovery auth and runtime delegation both pass without token leakage.

- [ ] **Step 7: Commit and report Stage 2**

```powershell
git add backend/packages/harness/deerflow/config/extensions_config.py backend/packages/harness/deerflow/mcp backend/app/gateway/services.py backend/tests/test_mcp_delegation.py backend/tests/test_mcp_custom_interceptors.py backend/tests/test_mcp_diagnostics.py
git commit -m "feat(mcp): delegate runtime identity to inspector tools"
```

Stage 2 report must show `tools/list`, one authenticated `list_runs`, one denied scope, and the corresponding `mcp.tool.*` Timeline evidence.

---

## Stage 3: Reliability, Audit, And Deployment

### Task 7: Add Bounded Resilience, Audit, And Metrics

**Files:**
- Create/Modify: `flowlens_inspector_mcp/resilience.py`
- Create/Modify: `flowlens_inspector_mcp/audit.py`
- Create/Modify: `flowlens_inspector_mcp/telemetry.py`
- Modify: `flowlens_inspector_mcp/gateway_client.py`
- Modify: `flowlens_inspector_mcp/server.py`
- Create: `backend/packages/harness/deerflow/persistence/mcp_audit/`
- Modify: `backend/packages/harness/deerflow/persistence/models/__init__.py`
- Create: `backend/packages/harness/deerflow/persistence/migrations/versions/20260728_0002_flowlens_mcp_audit.py`
- Create: `backend/tests/flowlens_inspector_mcp/test_resilience.py`
- Create: `backend/tests/flowlens_inspector_mcp/test_audit.py`
- Create: `backend/tests/flowlens_inspector_mcp/test_metrics.py`

**Interfaces:**
- Produces: `RetryPolicy`, `CircuitBreaker`, `ConcurrencyLimiter`, and `RateLimiter`.
- Produces: `InMemoryTokenBucket` and `RedisTokenBucket`.
- Produces: `ToolExecutor.execute(...)`.
- Produces: append-only `McpAuditRepository.insert(event)`.
- Produces: Prometheus counters, histograms, gauges, and circuit-state metric.

Use these boundaries:

```python
class RateLimiter(Protocol):
    async def acquire(self, key: str, *, capacity: int, period_seconds: int) -> bool: ...


class ToolExecutor:
    async def execute(
        self,
        *,
        tool_name: str,
        principal: AccessPrincipal,
        target_run_ids: tuple[str, ...],
        operation: Callable[[], Awaitable[T]],
    ) -> T: ...
```

`ToolExecutor` owns concurrency, rate limiting, timing, metric updates, and the final audit write. `GatewayClient` owns HTTP timeout, retry, status mapping, and circuit state.

- [ ] **Step 1: Write failing failure-policy tests**

```python
@pytest.mark.anyio
async def test_gateway_retries_503_twice_then_opens_circuit(client):
    client.transport.queue_statuses(503, 503, 503)
    with pytest.raises(DependencyUnavailable):
        await client.list_runs(token="token", limit=20)
    assert client.transport.call_count == 3
    assert client.circuit.state == "open"


@pytest.mark.anyio
async def test_audit_whitelist_drops_sensitive_payload(audit_repo):
    with pytest.raises(ValidationError):
        McpAuditEvent(
            request_id="req-1",
            tool_name="get_run_diagnostics",
            user_id="user-a",
            tenant_id="tenant-a",
            status="success",
            authorization="Bearer secret",
        )

    await audit_repo.insert(McpAuditEvent(
        request_id="req-1",
        tool_name="get_run_diagnostics",
        user_id="user-a",
        tenant_id="tenant-a",
        status="success",
    ))
    stored = await audit_repo.get("req-1")
    assert "authorization" not in stored
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
uv run pytest tests/flowlens_inspector_mcp/test_resilience.py tests/flowlens_inspector_mcp/test_audit.py tests/flowlens_inspector_mcp/test_metrics.py -q
```

Expected: fail because resilience, audit, and metrics implementations are absent.

- [ ] **Step 3: Implement retry, cancellation, and circuit behavior**

Retry only connection errors and `502/503/504`; never retry `400/401/403/404/422/429`. Respect cancellation. Open after five consecutive dependency failures, wait 15 seconds, allow one half-open probe, and close only on success.

- [ ] **Step 4: Implement limiters**

Use the key:

```text
tenant_id:user_id:tool_name
```

Defaults:

- general tools: 60/minute
- Timeline: 30/minute
- comparison: 10/minute
- process concurrency: 32

Redis uses one atomic Lua token-bucket operation. Loss of Redis produces an explicit configured policy: fail closed in enterprise mode and use the in-memory limiter only in local mode.

- [ ] **Step 5: Implement append-only audit**

Persist only the approved columns from the design. `McpAuditRepository` exposes `insert` and test-only lookup; no production update/delete API exists. The MCP database role documentation grants only `INSERT` and controlled `SELECT`.

Create migration `20260728_0002_flowlens_mcp_audit.py` with `down_revision` pointing to the tenant migration. Never modify the already-applied `0001` migration.

The MCP service lifespan initializes a dedicated SQLAlchemy engine from the configured application database URL, constructs `McpAuditRepository`, and disposes the engine during graceful shutdown. It does not use this connection to read Run or Timeline data.

- [ ] **Step 6: Instrument metrics and trace correlation**

Record tool requests, results, duration, retries, rate limits, active calls, Gateway errors, and circuit state. Propagate or create `request_id`, `traceparent`, and `origin_run_id`; never use a token as a metric label.

- [ ] **Step 7: Verify GREEN and full package regressions**

Run:

```powershell
uv run pytest tests/flowlens_inspector_mcp -q
uv run ruff check packages/flowlens-inspector-mcp packages/harness/deerflow/persistence/mcp_audit
```

Expected: resilience state transitions, append-only audit, and metric updates pass.

- [ ] **Step 8: Commit**

```powershell
git add backend/packages/flowlens-inspector-mcp backend/packages/harness/deerflow/persistence/mcp_audit backend/packages/harness/deerflow/persistence/models backend/packages/harness/deerflow/persistence/migrations backend/tests/flowlens_inspector_mcp
git commit -m "feat(mcp): add inspector resilience and audit"
```

### Task 8: Package The Local And Enterprise Docker Paths

**Files:**
- Create: `backend/Dockerfile.mcp`
- Modify: `docker/docker-compose-dev.yaml`
- Modify: `docker/docker-compose.yaml`
- Create: `docker/docker-compose-flowlens-mcp-enterprise.yaml`
- Modify: `docker/nginx/nginx.conf`
- Modify: `backend/packages/harness/deerflow/config/app_config.py`
- Modify: `.env.example`
- Modify: `extensions_config.example.json`
- Modify: `extensions_config.json`
- Create: `backend/scripts/generate_mcp_keys.py`
- Create: `backend/scripts/migrate_flowlens_mcp.py`
- Create: `backend/tests/test_mcp_key_generation.py`
- Create: `backend/tests/test_database_env_override.py`

**Interfaces:**
- Produces: `python backend/scripts/generate_mcp_keys.py`.
- Produces: `python backend/scripts/migrate_flowlens_mcp.py upgrade`.
- Produces: local `flowlens-inspector-mcp:8010`.
- Produces: enterprise Compose overlay with PostgreSQL and Redis.
- Produces: internal URL `http://flowlens-inspector-mcp:8010/mcp`.

- [ ] **Step 1: Write failing configuration and key tests**

```python
def test_database_environment_override_selects_postgres(monkeypatch, config_file):
    monkeypatch.setenv("DEER_FLOW_DATABASE_BACKEND", "postgres")
    monkeypatch.setenv("DATABASE_URL", "postgresql://deerflow:test@postgres:5432/deerflow")
    config = AppConfig.from_file(config_file)
    assert config.database.backend == "postgres"


def test_key_generator_writes_private_0600_and_public_key(tmp_path):
    generate_key_pair(tmp_path)
    assert (tmp_path / "private.pem").exists()
    assert (tmp_path / "public.pem").exists()
    assert (tmp_path / "private.pem").read_text().startswith("-----BEGIN PRIVATE KEY-----")
    if os.name != "nt":
        assert stat.S_IMODE((tmp_path / "private.pem").stat().st_mode) == 0o600
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
uv run pytest tests/test_mcp_key_generation.py tests/test_database_env_override.py -q
```

Expected: fail because key generation and database environment override are absent.

- [ ] **Step 3: Build a non-root MCP image**

`backend/Dockerfile.mcp` uses a builder stage, installs only the MCP workspace package and dependencies, creates a non-root `flowlens` user, exposes 8010, and starts:

```text
python -m flowlens_inspector_mcp
```

- [ ] **Step 4: Add local Compose wiring without a startup cycle**

Start MCP before Gateway using `/health/live`; do not make MCP readiness depend on Gateway for Compose ordering. Gateway reaches MCP on the internal network. MCP `/health/ready` may report Gateway degradation after both processes start.

Mount only the private key into Gateway. MCP validates through Gateway JWKS and never receives the private key.

- [ ] **Step 5: Add the enterprise overlay**

The overlay adds PostgreSQL, Redis, health checks, persistent volumes, and:

```text
DEER_FLOW_DATABASE_BACKEND=postgres
DATABASE_URL=postgresql://deerflow:${POSTGRES_PASSWORD}@postgres:5432/deerflow
FLOWLENS_MCP_RATE_LIMIT_BACKEND=redis
FLOWLENS_MCP_REDIS_URL=redis://redis:6379/0
```

Add an AppConfig environment override test so no duplicate full `config.yaml` is needed.

- [ ] **Step 6: Add Nginx and extension configuration**

Proxy `/mcp` with buffering disabled, bounded body size, correct forwarded headers, and Streamable HTTP timeouts. Add a disabled `flowlens_inspector` entry to committed config and an enabled example using service OAuth plus `delegatedAuth`; secrets use `$FLOWLENS_MCP_CLIENT_SECRET`. Remove the non-resolving `my_package.mcp.auth:build_auth_interceptor` sample from the active committed config because delegated auth is now a built-in interceptor.

- [ ] **Step 7: Verify Compose and container health**

Run:

```powershell
docker compose -f docker/docker-compose-dev.yaml config
docker compose -f docker/docker-compose.yaml config
docker compose -f docker/docker-compose.yaml -f docker/docker-compose-flowlens-mcp-enterprise.yaml config
uv run pytest tests/test_mcp_key_generation.py tests/test_database_env_override.py -q
```

Expected: all Compose models validate and focused tests pass.

- [ ] **Step 8: Commit and report Stage 3**

```powershell
git add backend/Dockerfile.mcp docker .env.example extensions_config.example.json extensions_config.json backend/packages/harness/deerflow/config/app_config.py backend/scripts/generate_mcp_keys.py backend/scripts/migrate_flowlens_mcp.py backend/tests/test_mcp_key_generation.py backend/tests/test_database_env_override.py
git commit -m "feat(mcp): package enterprise inspector deployment"
```

Stage 3 report must show local live/ready output, one forced Gateway timeout with retry/circuit evidence, one audit row, and validated enterprise Compose.

---

## Stage 4: Skill, End-To-End Evidence, And Teaching Materials

### Task 9: Add The FlowLens Incident Response Skill

**Files:**
- Create: `skills/public/flowlens-incident-response/SKILL.md`
- Create: `skills/public/flowlens-incident-response/references/diagnostic-playbook.md`
- Create: `skills/public/flowlens-incident-response/references/output-format.md`
- Create: `skills/public/flowlens-incident-response/evals/trigger_eval_set.json`
- Create: `skills/public/flowlens-incident-response/evals/evals.json`
- Create: `backend/tests/test_flowlens_incident_skill.py`

**Interfaces:**
- Produces: intent-triggered incident investigation SOP.
- Requires: the exact five MCP tool names.
- Produces: conclusion, evidence, impact, remediation, and uncertainty sections.
- Invariant: every root-cause claim cites a Run ID and Timeline event sequence.

- [ ] **Step 1: Write failing Skill contract tests**

```python
def test_skill_references_only_real_inspector_tools(skill_text):
    expected = {
        "flowlens_inspector_health_check",
        "flowlens_inspector_list_runs",
        "flowlens_inspector_get_run_diagnostics",
        "flowlens_inspector_get_timeline_window",
        "flowlens_inspector_compare_runs",
    }
    assert expected <= set(extract_backticked_tool_names(skill_text))


def test_skill_forbids_invented_evidence(skill_text):
    assert "不得根据缺失事件猜测根因" in skill_text
    assert "provisional" in skill_text
    assert "partial" in skill_text
```

- [ ] **Step 2: Run tests to verify RED**

Run:

```powershell
uv run pytest tests/test_flowlens_incident_skill.py -q
```

Expected: fail because the Skill does not exist.

- [ ] **Step 3: Write focused Skill frontmatter and workflow**

The description triggers on requests to diagnose a failed/slow Agent run, compare runs, explain Tool/MCP/Subagent failures, or produce an evidence-backed incident report. It must not trigger for ordinary chat, code editing, or generic MCP education. The Skill names the `flowlens_inspector_*` tools visible to DeerFlow while documenting the corresponding unprefixed MCP server contract.

- [ ] **Step 4: Write the playbook and report contract**

The playbook enforces:

```text
locate run -> deterministic diagnosis -> evidence window -> optional baseline comparison -> report
```

The output format requires `run_id`, evidence sequence numbers, completeness state, and no secret/raw-content fields.

- [ ] **Step 5: Add trigger and behavior evals**

Include positive, negative, ambiguous, running-run, partial-data, cross-run comparison, and MCP-unavailable cases. Expected behavior names the first tool and required final sections rather than relying on exact prose.

- [ ] **Step 6: Verify GREEN and commit**

Run:

```powershell
uv run pytest tests/test_flowlens_incident_skill.py -q
```

Then:

```powershell
git add skills/public/flowlens-incident-response backend/tests/test_flowlens_incident_skill.py
git commit -m "feat(skills): add FlowLens incident response playbook"
```

### Task 10: Prove The Complete Flow And Publish Only Measured Evidence

**Files:**
- Create: `backend/scripts/seed_agentops_runs.py`
- Create: `backend/scripts/benchmark_inspector_mcp.py`
- Create: `scripts/verify_flowlens_mcp.ps1`
- Create: `backend/tests/test_flowlens_inspector_e2e.py`
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Create: `docs/flowlens-inspector-mcp.md`
- Modify: relevant GitHub CI workflow only after local commands pass.

**Interfaces:**
- Produces: deterministic success, Tool Error, timeout, and cross-tenant fixtures.
- Produces: direct MCP E2E test and manual real-model acceptance script.
- Produces: reproducible P50/P95/P99 benchmark JSON.
- Produces: Chinese operator and interview explanation.

- [ ] **Step 1: Write the failing end-to-end test**

```python
@pytest.mark.anyio
async def test_runtime_calls_remote_inspector_and_records_mcp_evidence(full_stack):
    result = await full_stack.ask("请使用 FlowLens 调查最近一次失败，并引用证据事件。")
    assert result.contains_run_id("failed-run")
    assert result.contains_event_sequence()

    events = await full_stack.events_for_origin_run()
    assert "mcp.tool.start" in {event["event_type"] for event in events}
    assert "mcp.tool.end" in {event["event_type"] for event in events}
```

- [ ] **Step 2: Run test to verify RED**

Run:

```powershell
uv run pytest tests/test_flowlens_inspector_e2e.py -q
```

Expected: fail until fixture seeding, service startup, delegation, and Skill wiring are connected.

- [ ] **Step 3: Implement deterministic seed and benchmark scripts**

The seed script accepts `--runs`, `--events-per-run`, `--tenant`, `--user`, and `--scenario`. The benchmark calls real Streamable HTTP tools, records environment metadata, and writes JSON containing sample count, P50, P95, P99, error count, and configuration.

- [ ] **Step 4: Implement the PowerShell verification path**

`verify_flowlens_mcp.ps1` performs:

1. Required environment validation without printing secrets.
2. Key generation when absent.
3. Docker build/start.
4. Live and ready checks.
5. Token acquisition.
6. MCP `tools/list`.
7. Authorized and unauthorized tool calls.
8. Audit and Timeline evidence checks.
9. Optional PostgreSQL/Redis profile.
10. Clear stop/cleanup instructions without deleting persistent user data.

- [ ] **Step 5: Make deterministic E2E GREEN**

Run:

```powershell
uv run pytest tests/test_flowlens_inspector_e2e.py tests/flowlens_inspector_mcp tests/test_mcp_delegation.py tests/test_flowlens_incident_skill.py -q
uv run ruff check packages/flowlens-inspector-mcp packages/harness/deerflow/mcp app/gateway scripts
```

Expected: all selected tests pass and Ruff reports no errors.

- [ ] **Step 6: Run the complete Docker acceptance**

Run from repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/verify_flowlens_mcp.ps1
```

Expected: script prints successful live/ready, discovery, authorized query, denied cross-tenant query, audit, and Timeline evidence checks.

- [ ] **Step 7: Perform the user-led real-model demonstration**

The user starts DeerFlow, creates one normal run and one controlled failure, then sends:

```text
请使用 FlowLens Incident Response 调查本会话最近一次失败。
先给出确定性根因，再引用关键 Timeline 事件；如果数据不完整请明确说明。
```

Verify the final answer, the selected MCP tools, downloaded evidence, audit row, and `/agentops` Timeline together. Record only observed output.

- [ ] **Step 8: Benchmark SQLite and enterprise profiles**

Run both:

```powershell
cd backend
uv run python scripts/benchmark_inspector_mcp.py --runs 1000 --events-per-run 100 --output ../artifacts/mcp-benchmark-sqlite.json
```

```powershell
uv run python scripts/benchmark_inspector_mcp.py --runs 1000 --events-per-run 100 --profile enterprise --output ../artifacts/mcp-benchmark-postgres.json
```

Do not place numbers in README until both output files exist and are reviewed.

- [ ] **Step 9: Update documentation with verified commands and evidence**

Document:

- Architecture and trust boundaries.
- Tool contracts and Skill workflow.
- Local and enterprise startup.
- Token claims and scope table.
- Failure handling and audit fields.
- Three demonstration scenarios.
- Actual test and benchmark output with environment.
- Honest boundary: local end-to-end and fault-injection validation, not production customer deployment.

- [ ] **Step 10: Run the final verification gate**

Run:

```powershell
cd backend
$env:PYTHONPATH='.'
uv run pytest -q
uv run ruff check .
cd ..
docker compose -f docker/docker-compose-dev.yaml config
docker compose -f docker/docker-compose.yaml -f docker/docker-compose-flowlens-mcp-enterprise.yaml config
powershell -ExecutionPolicy Bypass -File scripts/verify_flowlens_mcp.ps1
git diff --check
git status --short
```

Expected: backend suite and Ruff pass, both Compose configurations validate, live-stack verification succeeds, no whitespace errors exist, and only intentional uncommitted evidence files remain.

- [ ] **Step 11: Commit and report Stage 4**

```powershell
git add backend/scripts scripts/verify_flowlens_mcp.ps1 backend/tests/test_flowlens_inspector_e2e.py README.md docs .github
git commit -m "docs(mcp): publish verified inspector workflow"
```

Stage 4 report must distinguish automated evidence, user-led real-model evidence, benchmark measurements, and unverified production assumptions.

---

## Review Checkpoints

- **Checkpoint A after Stage 1:** inspect JWT claims, Gateway Bearer behavior, tenant migration, and cross-tenant `404`.
- **Checkpoint B after Stage 2:** inspect five MCP schemas, a real Streamable HTTP tool call, ToolMessage return, and `mcp.tool.*` events.
- **Checkpoint C after Stage 3:** inspect timeout/retry/circuit behavior, audit redaction, Prometheus metrics, and both Docker profiles.
- **Checkpoint D after Stage 4:** run the demonstration together and compare every README/result claim against fresh artifacts.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-07-28-flowlens-inspector-mcp.md`.

The selected execution method is **Inline Execution**: execute Stage 1 through Stage 4 in this task, stop after each stage for the user-facing report and hands-on explanation, and do not use task-per-subagent development.
