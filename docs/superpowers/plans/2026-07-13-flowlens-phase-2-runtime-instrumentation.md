# FlowLens Phase 2 Runtime Instrumentation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Emit complete, correlated, privacy-safe FlowLens runtime evidence for tools, subagents, rollback, MCP, and memory operations.

**Architecture:** Extend RunJournal with a narrow diagnostic-recorder interface reused by runtime components. Normal in-run events use the journal buffer; background Memory updater events use a thread-safe direct-write method scheduled on the journal owner loop so they can be persisted after the Agent task returns.

**Tech Stack:** Python 3.12, LangChain callbacks, LangGraph Runtime injection, asyncio, threading, MCP adapters, Pytest, Ruff

## Global Constraints

- Event production must be best-effort and must never change Agent control flow.
- Event metadata must be small, structured, and free of raw prompts, memory text, credentials, and OAuth headers.
- Every start/end/error family uses a stable `span_id`; nested work includes `parent_span_id` when available.
- Runtime instrumentation must preserve existing SSE events and ToolMessage behavior.
- Background diagnostics errors are logged and isolated from Memory update success/failure.
- MCP transport behavior and session cleanup semantics must remain unchanged.

---

## File Structure

- Create: `backend/packages/harness/deerflow/runtime/diagnostics/emitter.py` - recorder protocol and runtime callback lookup.
- Modify: `backend/packages/harness/deerflow/runtime/journal.py` - generic diagnostic recording and Tool spans.
- Modify: `backend/packages/harness/deerflow/tools/builtins/task_tool.py` - Subagent lifecycle events.
- Modify: `backend/packages/harness/deerflow/runtime/runs/worker.py` - Rollback lifecycle events.
- Modify: `backend/packages/harness/deerflow/mcp/tools.py` - MCP tool metadata/events.
- Modify: `backend/packages/harness/deerflow/mcp/session_pool.py` - session created/reused result.
- Modify: `backend/packages/harness/deerflow/mcp/oauth.py` - OAuth refresh evidence without tokens.
- Modify: `backend/packages/harness/deerflow/agents/middlewares/dynamic_context_middleware.py` - Memory injection evidence.
- Modify: `backend/packages/harness/deerflow/agents/middlewares/memory_middleware.py` - Memory update queued evidence.
- Modify: `backend/packages/harness/deerflow/agents/memory/queue.py` - background update lifecycle.
- Create: `backend/tests/test_run_journal_tool_events.py`.
- Create: `backend/tests/test_task_tool_diagnostics.py`.
- Create: `backend/tests/test_run_worker_rollback_diagnostics.py`.
- Create: `backend/tests/test_mcp_diagnostics.py`.
- Create: `backend/tests/test_memory_diagnostics.py`.
- Create: `backend/tests/test_flowlens_runtime_integration.py`.

### Task 1: Add The Diagnostic Recorder Interface

**Files:**
- Create: `runtime/diagnostics/emitter.py`.
- Modify: `runtime/journal.py`.
- Test: `tests/test_run_journal.py` and new `tests/test_run_journal_tool_events.py`.

**Interfaces:**
- Produces: `DiagnosticRecorder` protocol.
- Produces: `find_diagnostic_recorder(runtime: Any) -> DiagnosticRecorder | None`.
- Produces: `RunJournal.record_diagnostic_event(...) -> None`.
- Produces: `RunJournal.record_diagnostic_event_threadsafe(...) -> None`.

- [ ] **Step 1: Write failing recorder tests**

```python
def test_find_diagnostic_recorder_unwraps_callback_manager():
    journal = MagicMock(spec=RunJournal)
    runtime = SimpleNamespace(config={"callbacks": AsyncCallbackManager([journal])})
    assert find_diagnostic_recorder(runtime) is journal

@pytest.mark.anyio
async def test_record_diagnostic_event_persists_structured_metadata():
    store = MemoryRunEventStore()
    journal = RunJournal("run-1", "thread-1", store, flush_threshold=20)
    journal.record_diagnostic_event(
        "subagent.start",
        component="researcher",
        status="running",
        span_id="sub-1",
        parent_span_id="task-1",
        metadata={"subagent_type": "researcher"},
    )
    await journal.flush()
    event = (await store.list_events("thread-1", "run-1"))[0]
    assert event["metadata"]["span_id"] == "sub-1"
    assert event["metadata"]["parent_span_id"] == "task-1"
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_run_journal_tool_events.py -q`
Expected: fail because the recorder interface does not exist.

- [ ] **Step 3: Implement the protocol and lookup**

```python
class DiagnosticRecorder(Protocol):
    def record_diagnostic_event(
        self,
        event_type: str,
        *,
        component: str,
        status: str,
        content: str | dict[str, Any] = "",
        span_id: str | None = None,
        parent_span_id: str | None = None,
        duration_ms: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None: ...

    def record_diagnostic_event_threadsafe(self, event_type: str, **kwargs: Any) -> None: ...
```

`find_diagnostic_recorder` must support `None`, a callback list, and `BaseCallbackManager.handlers`. Match handlers by the two recorder methods, not by concrete class.

- [ ] **Step 4: Implement RunJournal recording**

Merge standard metadata exactly once:

```python
payload = {
    "schema_version": 1,
    "component": component,
    "status": status,
    "span_id": span_id,
    "parent_span_id": parent_span_id,
    "duration_ms": duration_ms,
    **(metadata or {}),
}
```

Capture the current running loop as `_diagnostic_owner_loop`. The thread-safe method must call `asyncio.run_coroutine_threadsafe(self._store.put(...), loop)` and attach a callback that logs exceptions without raising into the Memory updater thread.

- [ ] **Step 5: Verify GREEN and journal regressions**

Run:

```powershell
uv run pytest tests/test_run_journal.py tests/test_run_journal_tool_events.py tests/test_run_event_store.py -q
```

Expected: all selected tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/packages/harness/deerflow/runtime/diagnostics/emitter.py backend/packages/harness/deerflow/runtime/journal.py backend/tests/test_run_journal_tool_events.py
git commit -m "feat(flowlens): add runtime diagnostic recorder"
```

### Task 2: Emit Generic Tool Spans

**Files:**
- Modify: `runtime/journal.py`.
- Test: `test_run_journal_tool_events.py`.

**Interfaces:**
- Consumes: `record_diagnostic_event`.
- Produces: `tool.start`, `tool.end`, `tool.error` and MCP-prefixed equivalents.

- [ ] **Step 1: Add failing Tool callback tests**

```python
@pytest.mark.anyio
async def test_tool_callbacks_emit_one_correlated_span():
    journal, store = make_journal()
    callback_id = uuid4()
    journal.on_tool_start({"name": "bash"}, "echo hi", run_id=callback_id, inputs={"command": "echo hi"})
    journal.on_tool_end(ToolMessage(content="hi", name="bash", tool_call_id="tc-1"), run_id=callback_id)
    await journal.flush()
    events = await store.list_events("thread-1", "run-1")
    assert [e["event_type"] for e in events if e["event_type"].startswith("tool.")] == ["tool.start", "tool.end"]
    assert events[0]["metadata"]["span_id"] == events[1]["metadata"]["span_id"]

@pytest.mark.anyio
async def test_mcp_metadata_changes_tool_event_family():
    journal, store = make_journal()
    callback_id = uuid4()
    journal.on_tool_start({"name": "github_search"}, "x", run_id=callback_id, metadata={"mcp_server": "github", "mcp_tool": "search"})
    journal.on_tool_error(TimeoutError("late"), run_id=callback_id)
    await journal.flush()
    assert [e["event_type"] for e in await store.list_events("thread-1", "run-1")] == ["mcp.tool.start", "mcp.tool.error"]
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_run_journal_tool_events.py -q`
Expected: fail because Tool diagnostic spans are absent.

- [ ] **Step 3: Implement Tool span state**

Store per-callback state:

```python
self._tool_spans: dict[str, tuple[float, str, str, str | None]] = {}
# callback id -> (monotonic start, event prefix, component, parent span)
```

Prefer `inputs.get("tool_call_id")` as the span id when present; otherwise use `str(run_id)`. Preserve current `llm.tool.result` message emission.

- [ ] **Step 4: Verify GREEN and Tool regressions**

Run: `uv run pytest tests/test_run_journal_tool_events.py tests/test_tool_error_handling_middleware.py tests/test_task_tool_core_logic.py -q`
Expected: pass.

- [ ] **Step 5: Commit**

```powershell
git add backend/packages/harness/deerflow/runtime/journal.py backend/tests/test_run_journal_tool_events.py
git commit -m "feat(flowlens): record tool execution spans"
```

### Task 3: Emit Subagent Lifecycle Evidence

**Files:**
- Modify: `tools/builtins/task_tool.py`.
- Create: `tests/test_task_tool_diagnostics.py`.

**Interfaces:**
- Consumes: `find_diagnostic_recorder(runtime)`.
- Produces: `subagent.start`, `subagent.end`, `subagent.error`, `subagent.timeout`, `subagent.cancelled`.

- [ ] **Step 1: Write failing terminal-state tests**

```python
@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status", "event_type"),
    [
        (SubagentStatus.COMPLETED, "subagent.end"),
        (SubagentStatus.FAILED, "subagent.error"),
        (SubagentStatus.TIMED_OUT, "subagent.timeout"),
        (SubagentStatus.CANCELLED, "subagent.cancelled"),
    ],
)
async def test_task_tool_records_terminal_subagent_event(status, event_type, runtime_with_recorder):
    ...
    assert runtime_with_recorder.recorder.record_diagnostic_event.call_args_list[-1].args[0] == event_type
```

Construct each fake result with existing `SubagentResult`/`SubagentStatus`; do not duplicate a fake enum.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_task_tool_diagnostics.py -q`
Expected: fail because no explicit lifecycle events are recorded.

- [ ] **Step 3: Record start and terminal events**

Immediately after `execute_async`:

```python
recorder = find_diagnostic_recorder(runtime)
subagent_span_id = f"subagent:{tool_call_id}"
if recorder:
    recorder.record_diagnostic_event(
        "subagent.start",
        component=subagent_type,
        status="running",
        span_id=subagent_span_id,
        parent_span_id=tool_call_id,
        metadata={"task_id": task_id, "description": description, "timeout_seconds": config.timeout_seconds},
    )
```

At each terminal return, emit one matching event with duration measured from `time.monotonic()`. Include only error type/short error summary, never the full delegated prompt or final result.

- [ ] **Step 4: Verify GREEN and existing task behavior**

Run: `uv run pytest tests/test_task_tool_diagnostics.py tests/test_task_tool_core_logic.py tests/test_subagent_status_contract.py tests/test_subagent_executor.py -q`
Expected: all selected tests pass.

- [ ] **Step 5: Commit**

```powershell
git add backend/packages/harness/deerflow/tools/builtins/task_tool.py backend/tests/test_task_tool_diagnostics.py
git commit -m "feat(flowlens): record subagent lifecycle"
```

### Task 4: Emit Rollback Evidence From The Worker

**Files:**
- Modify: `runtime/runs/worker.py`.
- Create: `tests/test_run_worker_rollback_diagnostics.py`.

**Interfaces:**
- Consumes: the worker's existing `RunJournal` instance.
- Produces: `checkpoint.rollback.start`, `.end`, `.error`.

- [ ] **Step 1: Write failing rollback tests**

```python
@pytest.mark.anyio
async def test_successful_rollback_records_start_and_end(fake_context):
    await run_agent(fake_context.with_abort_action("rollback"))
    types = [event["event_type"] for event in fake_context.events]
    assert "checkpoint.rollback.start" in types
    assert "checkpoint.rollback.end" in types

@pytest.mark.anyio
async def test_failed_rollback_records_error_without_hiding_original_cancel(fake_context):
    fake_context.checkpointer.aput.side_effect = RuntimeError("restore failed")
    await run_agent(fake_context.with_abort_action("rollback"))
    assert any(e["event_type"] == "checkpoint.rollback.error" for e in fake_context.events)
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_run_worker_rollback_diagnostics.py -q`
Expected: fail because rollback events are absent.

- [ ] **Step 3: Instrument both rollback branches**

Use a shared helper around `_rollback_to_pre_run_checkpoint` so normal cancellation and exception cancellation produce the same events. Metadata may contain `pre_run_checkpoint_id` and restored checkpoint id, but never checkpoint channel values.

- [ ] **Step 4: Verify GREEN and rollback regressions**

Run: `uv run pytest tests/test_run_worker_rollback_diagnostics.py tests/test_run_worker_rollback.py tests/test_cancel_run_idempotent.py -q`
Expected: all selected tests pass.

- [ ] **Step 5: Commit**

```powershell
git add backend/packages/harness/deerflow/runtime/runs/worker.py backend/tests/test_run_worker_rollback_diagnostics.py
git commit -m "feat(flowlens): record checkpoint rollback evidence"
```

### Task 5: Instrument MCP Tools And Session Reuse

**Files:**
- Modify: `mcp/tools.py`, `mcp/session_pool.py`.
- Create: `tests/test_mcp_diagnostics.py`.

**Interfaces:**
- Produces: `MCPSessionPool.acquire_session(...) -> tuple[ClientSession, bool]` where bool means reused.
- Preserves: `get_session(...) -> ClientSession` as a compatibility wrapper.

- [ ] **Step 1: Write failing session and metadata tests**

```python
@pytest.mark.anyio
async def test_acquire_session_reports_reuse(pool, connection):
    first, first_reused = await pool.acquire_session("github", "thread-1", connection)
    second, second_reused = await pool.acquire_session("github", "thread-1", connection)
    assert first is second
    assert first_reused is False
    assert second_reused is True

def test_loaded_mcp_tool_has_safe_diagnostic_metadata():
    assert tool.metadata["mcp_server"] == "github"
    assert tool.metadata["mcp_transport"] == "stdio"
    assert "Authorization" not in str(tool.metadata)
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_mcp_diagnostics.py tests/test_mcp_session_pool.py -q`
Expected: fail because `acquire_session` and metadata are absent.

- [ ] **Step 3: Implement compatible acquisition**

Move current `get_session` body to `acquire_session`, returning `(session, True)` from the live-entry and joined-inflight paths, and `(session, False)` after creating a new entry. Keep:

```python
async def get_session(self, server_name: str, scope_key: str, connection: dict[str, Any]) -> ClientSession:
    session, _ = await self.acquire_session(server_name, scope_key, connection)
    return session
```

- [ ] **Step 4: Emit session/tool metadata**

The stdio wrapper records `mcp.session.reused` or `mcp.session.start` through the recorder found in `runtime`, then calls the session. Add safe metadata to every MCP tool, including HTTP/SSE tools, so RunJournal emits `mcp.tool.*` callbacks for all transports.

- [ ] **Step 5: Verify GREEN and MCP regressions**

Run: `uv run pytest tests/test_mcp_diagnostics.py tests/test_mcp_session_pool.py tests/test_mcp_sync_wrapper.py tests/test_mcp_custom_interceptors.py -q`
Expected: all selected tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/packages/harness/deerflow/mcp/tools.py backend/packages/harness/deerflow/mcp/session_pool.py backend/tests/test_mcp_diagnostics.py
git commit -m "feat(flowlens): observe MCP tools and sessions"
```

### Task 6: Instrument MCP OAuth Refresh Without Credentials

**Files:**
- Modify: `mcp/oauth.py`.
- Extend: `tests/test_mcp_diagnostics.py`, `tests/test_mcp_oauth.py`.

- [ ] **Step 1: Write failing OAuth tests**

```python
@pytest.mark.anyio
async def test_oauth_refresh_events_never_contain_token(recorder, oauth_config):
    await interceptor(request_with_runtime(recorder), handler)
    rendered = str(recorder.record_diagnostic_event.call_args_list)
    assert "access-token-value" not in rendered
    assert any(call.args[0] == "mcp.oauth.refresh" for call in recorder.record_diagnostic_event.call_args_list)

@pytest.mark.anyio
async def test_oauth_error_records_error_type_not_secret(recorder, failing_client):
    ...
    call = recorder.record_diagnostic_event.call_args_list[-1]
    assert call.args[0] == "mcp.oauth.error"
    assert call.kwargs["metadata"]["error_type"] == "HTTPStatusError"
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_mcp_oauth.py tests/test_mcp_diagnostics.py -q`
Expected: fail on missing OAuth events.

- [ ] **Step 3: Thread the recorder through token refresh**

Extend `get_authorization_header(server_name, *, recorder=None)` and `_fetch_token(server_name, oauth, *, recorder=None)`. Emit start as `mcp.oauth.refresh` with `status="running"`, success as the same event with `status="success"`, and failure as `mcp.oauth.error`. Metadata contains only server name, grant type, duration, and error type.

- [ ] **Step 4: Verify GREEN and commit**

Run: `uv run pytest tests/test_mcp_oauth.py tests/test_mcp_diagnostics.py tests/test_mcp_config_secrets.py -q`
Expected: all tests pass and no secret values appear.

```powershell
git add backend/packages/harness/deerflow/mcp/oauth.py backend/tests/test_mcp_oauth.py backend/tests/test_mcp_diagnostics.py
git commit -m "feat(flowlens): observe MCP authentication failures"
```

### Task 7: Instrument Memory Injection And Queueing

**Files:**
- Modify: `dynamic_context_middleware.py`, `memory_middleware.py`.
- Create: `tests/test_memory_diagnostics.py`.

- [ ] **Step 1: Write failing injection/queue tests**

```python
@pytest.mark.anyio
async def test_memory_injection_records_size_without_content(runtime_with_recorder):
    result = await middleware.abefore_agent(state, runtime_with_recorder)
    calls = runtime_with_recorder.recorder.record_diagnostic_event.call_args_list
    assert calls[-1].args[0] == "memory.inject.end"
    assert calls[-1].kwargs["metadata"]["memory_chars"] > 0
    assert "private memory" not in str(calls)

def test_memory_after_agent_records_queued_and_passes_recorder(runtime_with_recorder, queue):
    middleware.after_agent(state, runtime_with_recorder)
    queue.add.assert_called_once()
    assert queue.add.call_args.kwargs["diagnostic_recorder"] is runtime_with_recorder.recorder
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_memory_diagnostics.py -q`
Expected: fail because Memory events and recorder queue argument are absent.

- [ ] **Step 3: Instrument injection states**

Record `memory.inject.start` before injection. Record `.end` with `has_memory`, `memory_chars`, and duration; record `.skipped` for disabled/no-memory paths; record `.error` for exceptions/timeouts. Refactor `_build_full_reminder` to return `(reminder_text, memory_chars)` internally so raw memory never enters event metadata.

- [ ] **Step 4: Instrument queue handoff**

Add `diagnostic_recorder: DiagnosticRecorder | None = None` and `diagnostic_span_id: str | None = None` to `ConversationContext` and queue `add`/`add_nowait`. `MemoryMiddleware.after_agent` emits `memory.update.queued` and passes the recorder plus `span_id=f"memory-update:{thread_id}:{time.time_ns()}"`.

- [ ] **Step 5: Verify GREEN and middleware regressions**

Run: `uv run pytest tests/test_memory_diagnostics.py tests/test_dynamic_context_middleware.py tests/test_memory_queue.py tests/test_memory_prompt_injection.py -q`
Expected: all selected tests pass.

- [ ] **Step 6: Commit**

```powershell
git add backend/packages/harness/deerflow/agents/middlewares/dynamic_context_middleware.py backend/packages/harness/deerflow/agents/middlewares/memory_middleware.py backend/packages/harness/deerflow/agents/memory/queue.py backend/tests/test_memory_diagnostics.py
git commit -m "feat(flowlens): observe memory injection and queueing"
```

### Task 8: Record Background Memory Update Completion

**Files:**
- Modify: `agents/memory/queue.py` only; preserve the existing `MemoryUpdater.update_memory(...) -> bool` contract.
- Extend: `tests/test_memory_diagnostics.py`, `tests/test_memory_queue.py`.

- [ ] **Step 1: Write failing background-thread tests**

```python
def test_memory_queue_records_start_and_end_from_background_thread(recorder, successful_updater):
    queue.add("thread-1", messages, diagnostic_recorder=recorder, diagnostic_span_id="mem-1")
    queue.flush()
    event_types = [call.args[0] for call in recorder.record_diagnostic_event_threadsafe.call_args_list]
    assert event_types == ["memory.update.start", "memory.update.end"]

def test_memory_queue_records_error_without_message_content(recorder, failing_updater):
    ...
    call = recorder.record_diagnostic_event_threadsafe.call_args_list[-1]
    assert call.args[0] == "memory.update.error"
    assert "private conversation" not in str(call)
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/test_memory_diagnostics.py tests/test_memory_queue.py -q`
Expected: fail because background lifecycle is not emitted.

- [ ] **Step 3: Emit thread-safe lifecycle events**

Before `MemoryUpdater.update_memory`, emit `.start` with queue delay computed from `ConversationContext.timestamp`. Map its existing Boolean return value to `.end` with `status="success"` for `True` and `status="skipped"` for `False`; emit `.error` with `error_type` and a bounded safe summary when the call raises. Event failures must be caught inside the recorder and must not alter updater success.

- [ ] **Step 4: Verify GREEN and updater regressions**

Run: `uv run pytest tests/test_memory_diagnostics.py tests/test_memory_queue.py tests/test_memory_updater.py tests/test_memory_updater_user_isolation.py -q`
Expected: all selected tests pass.

- [ ] **Step 5: Commit**

```powershell
git add backend/packages/harness/deerflow/agents/memory/queue.py backend/tests/test_memory_diagnostics.py backend/tests/test_memory_queue.py
git commit -m "feat(flowlens): record memory update outcomes"
```

### Task 9: Runtime-To-Diagnostics Integration Fixtures

**Files:**
- Create: `tests/test_flowlens_runtime_integration.py`.
- Create: `backend/tests/fixtures/flowlens/tool_error.json`, `subagent_timeout.json`, `mcp_auth_error.json`, `memory_update_error.json`, `rollback.json`, and `success.json` as deterministic event-chain inputs.

- [ ] **Step 1: Write end-to-end in-process tests**

Cover six chains with real `MemoryRunEventStore` and real diagnostic builders:

```python
@pytest.mark.anyio
@pytest.mark.parametrize(
    ("events", "expected"),
    [
        (tool_error_events(), "TOOL_ERROR"),
        (subagent_timeout_events(), "SUBAGENT_TIMEOUT"),
        (rollback_with_tool_error_events(), "CHECKPOINT_ROLLBACK"),
        (mcp_auth_error_events(), "MCP_AUTH_ERROR"),
        (memory_injection_error_events(), "MEMORY_INJECTION_FAILED"),
        (successful_recovered_tool_error_events(), "NONE"),
    ],
)
async def test_runtime_evidence_builds_expected_primary_cause(events, expected):
    response = build_diagnostics_response(record_for(events), events, limit=5000, has_more=False)
    assert response["failure_attribution"]["primary_cause"] == expected
```

- [ ] **Step 2: Run and fix only contract mismatches**

Run: `uv run pytest tests/test_flowlens_runtime_integration.py -q`
Expected: pass after producers and Phase 1 consumers agree. Do not weaken assertions to accommodate inconsistent event names.

- [ ] **Step 3: Run the full Phase 2 gate and adjacent regressions**

Run the Phase 2 gate from the master plan, then:

```powershell
uv run pytest tests/test_task_tool_core_logic.py tests/test_subagent_executor.py tests/test_mcp_session_pool.py tests/test_mcp_oauth.py tests/test_memory_queue.py tests/test_memory_updater.py tests/test_run_worker_rollback.py -q
```

Expected: all selected tests pass.

- [ ] **Step 4: Credential scan and commit**

```powershell
rg -n "access-token-value|sk-test|private memory|private conversation" backend/tests/fixtures/flowlens backend/packages/harness/deerflow
git diff --check
git add backend/tests/test_flowlens_runtime_integration.py backend/tests/fixtures/flowlens
git commit -m "test(flowlens): verify runtime diagnostic chains"
```

Expected: credential scan returns no matches in production code or committed fixtures.
