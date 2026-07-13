# FlowLens AgentOps

FlowLens AgentOps is DeerFlow's backend-first runtime diagnostics layer. It converts append-only run events into a redacted timeline, aggregate metrics, deterministic failure attribution, and an optional LLM explanation that cannot replace the rule result.

## Architecture

- `runtime/diagnostics/timeline.py` normalizes message, model, tool, subagent, middleware, runtime, MCP, and memory events.
- `runtime/diagnostics/metrics.py` aggregates authoritative run counters and span-deduplicated event metrics.
- `runtime/diagnostics/attribution.py` selects one primary cause and preserves other matching signals as contributing causes.
- `runtime/diagnostics/redaction.py` recursively masks credentials and truncates oversized diagnostic values.
- `runtime/diagnostics/explainer.py` explains only redacted metrics and deterministic attribution, with no tools, bounded concurrency, timeout, and cache controls.
- `runtime/diagnostics/service.py` composes stable HTTP response contracts.
- `app/gateway/routers/agentops.py` exposes the authenticated user's run index.
- `app/gateway/routers/thread_runs.py` exposes per-run diagnostics.

The rule engine remains authoritative. An explanation failure never changes `primary_cause`, and raw Timeline content is not sent to the explanation model.

## API Contracts

All endpoints require the existing Gateway authentication and run permissions. A run requested through the wrong thread returns HTTP 404.

### Run Index

```http
GET /api/agentops/runs?limit=1&status=error
```

Supported filters are `status`, `started_after`, and `started_before`. Pagination uses an opaque URL-safe cursor and rejects malformed cursors with HTTP 422. The store query is scoped to the authenticated `user_id`.

Verified response:

```json
{
  "items": [
    {
      "run_id": "r2",
      "thread_id": "thread-r2",
      "status": "error",
      "created_at": "2026-01-02T00:00:00+00:00",
      "updated_at": "2026-01-02T00:00:00+00:00",
      "model_name": "test-model",
      "total_tokens": 10,
      "llm_call_count": 1,
      "message_count": 2
    }
  ],
  "has_more": true,
  "next_cursor": "eyJjcmVhdGVkX2F0IjoiMjAyNi0wMS0wMlQwMDowMDowMCswMDowMCIsInJ1bl9pZCI6InIyIn0"
}
```

### Paginated Timeline

```http
GET /api/threads/thread-diag/runs/run-diag/timeline?limit=2&after_seq=10
```

The optional repeatable `phase` filter accepts `message`, `model`, `tool`, `subagent`, `middleware`, `runtime`, `mcp`, `memory`, and `unknown`. `timeline` is retained as a backward-compatible alias of `items`.

Verified response:

```json
{
  "run_id": "run-diag",
  "thread_id": "thread-diag",
  "items": [
    {
      "seq": 11,
      "timestamp": "2026-01-01T00:00:11+00:00",
      "phase": "tool",
      "event_type": "tool.start",
      "component": "bash",
      "status": "running",
      "summary": "bash",
      "duration_ms": null,
      "span_id": "tool-11",
      "parent_span_id": null,
      "malformed": false,
      "metadata": {"tool_name": "bash", "span_id": "tool-11"}
    },
    {
      "seq": 12,
      "timestamp": "2026-01-01T00:00:12+00:00",
      "phase": "tool",
      "event_type": "tool.start",
      "component": "bash",
      "status": "running",
      "summary": "bash",
      "duration_ms": null,
      "span_id": "tool-12",
      "parent_span_id": null,
      "malformed": false,
      "metadata": {"tool_name": "bash", "span_id": "tool-12"}
    }
  ],
  "timeline": [
    {
      "seq": 11,
      "timestamp": "2026-01-01T00:00:11+00:00",
      "phase": "tool",
      "event_type": "tool.start",
      "component": "bash",
      "status": "running",
      "summary": "bash",
      "duration_ms": null,
      "span_id": "tool-11",
      "parent_span_id": null,
      "malformed": false,
      "metadata": {"tool_name": "bash", "span_id": "tool-11"}
    },
    {
      "seq": 12,
      "timestamp": "2026-01-01T00:00:12+00:00",
      "phase": "tool",
      "event_type": "tool.start",
      "component": "bash",
      "status": "running",
      "summary": "bash",
      "duration_ms": null,
      "span_id": "tool-12",
      "parent_span_id": null,
      "malformed": false,
      "metadata": {"tool_name": "bash", "span_id": "tool-12"}
    }
  ],
  "has_more": true,
  "next_after_seq": 12,
  "data_completeness": "partial",
  "warnings": []
}
```

Malformed metadata and unknown event types are preserved and reported through `warnings`; unknown data is not silently discarded.

### Diagnostics And Degraded Mode

```http
GET /api/threads/thread-diag/runs/run-diag/diagnostics
```

Diagnostics combines Timeline, Metrics, and deterministic Attribution. If the event store is unavailable, the endpoint still returns HTTP 200 with authoritative counters from the run record and marks event-derived data as degraded.

Verified degraded response:

```json
{
  "run_id": "run-diag",
  "thread_id": "thread-diag",
  "status": "error",
  "metrics": {
    "duration_ms": 2000,
    "total_events": 0,
    "total_tokens": 321,
    "tool_calls": 0,
    "errors": 0,
    "total_input_tokens": 0,
    "total_output_tokens": 0,
    "llm_call_count": 1,
    "lead_agent_tokens": 0,
    "subagent_tokens": 0,
    "middleware_tokens": 0,
    "message_count": 0,
    "tool_call_count": 0,
    "tool_error_count": 0,
    "subagent_count": 0,
    "subagent_error_count": 0,
    "rollback_performed": false,
    "final_status": "error",
    "failure_category": "UNKNOWN_RUNTIME_ERROR",
    "data_completeness": "degraded",
    "first_event_latency_ms": null
  },
  "failure_attribution": {
    "category": "UNKNOWN_RUNTIME_ERROR",
    "phase": "runtime",
    "confidence": 0.4,
    "root_cause": "Run failed without a more specific diagnostic signal.",
    "evidence": [{"seq": null, "event_type": "run.error", "summary": "tool failed"}],
    "suggested_action": "Inspect raw run events and server logs for this run_id.",
    "primary_cause": "UNKNOWN_RUNTIME_ERROR",
    "contributing_causes": []
  },
  "items": [],
  "timeline": [],
  "has_more": false,
  "next_after_seq": null,
  "data_completeness": "degraded",
  "warnings": [
    {
      "code": "event_store_unavailable",
      "message": "Timeline events are unavailable (OSError).",
      "seq": null
    }
  ]
}
```

Deterministic categories include checkpoint rollback, user interruption, guardrail denial, loop detection, subagent timeout/error, tool error, model error, MCP authentication/session/tool failures, memory read/write/update failures, unknown runtime error, and no failure.

### Redacted Export

```http
GET /api/threads/thread-diag/runs/run-diag/diagnostics/export
```

The response body uses the same stable contract as `/diagnostics` and adds:

```http
Content-Disposition: attachment; filename="flowlens-run-diag.json"
Content-Type: application/json
```

Bearer tokens, API keys, authorization fields, cookies, and other configured sensitive keys are recursively masked before serialization. Oversized strings and collections are bounded.

### Optional Explanation

```http
POST /api/threads/thread-diag/runs/run-diag/explanation
Content-Type: application/json

{"locale":"zh"}
```

Verified response:

```json
{
  "status": "success",
  "summary": "The web search tool failed.",
  "model": "test-model",
  "generated_at": "2026-01-01T00:00:03+00:00",
  "primary_cause": "TOOL_ERROR"
}
```

If model initialization, execution, or timeout fails, the endpoint returns `status: "error"` with a UTC `generated_at` value and preserves the same deterministic `primary_cause`.

## Verification

From `backend/`:

```powershell
$env:PYTHONPATH='.'
$env:UV_CACHE_DIR='..\.uv-cache'
uv run pytest tests/test_flowlens_timeline.py tests/test_flowlens_metrics.py tests/test_flowlens_attribution.py tests/test_flowlens_redaction.py tests/test_flowlens_explainer.py tests/test_agentops_runs_api.py tests/test_thread_run_diagnostics_api.py -q
uv run ruff check packages/harness/deerflow/runtime/diagnostics app/gateway/routers/agentops.py app/gateway/routers/thread_runs.py
```

Adjacent runtime, repository, event store, pagination, endpoint, and owner-isolation regressions are covered by the Phase 1 implementation plan under `docs/superpowers/plans/`.
