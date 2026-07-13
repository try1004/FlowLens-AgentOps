# FlowLens AgentOps

FlowLens AgentOps adds a lightweight observability layer for DeerFlow thread runs. It turns raw run events into interview-friendly and UI-friendly diagnostics: a normalized timeline, aggregate execution metrics, and failure attribution.

## Runtime Scope

- Timeline normalization lives in `packages/harness/deerflow/runtime/diagnostics/timeline.py`.
- Metrics aggregation lives in `packages/harness/deerflow/runtime/diagnostics/metrics.py`.
- Failure attribution lives in `packages/harness/deerflow/runtime/diagnostics/attribution.py`.
- API response composition lives in `packages/harness/deerflow/runtime/diagnostics/service.py`.
- Gateway exposure lives in `app/gateway/routers/thread_runs.py`.

## API

`GET /api/threads/{thread_id}/runs/{run_id}/timeline`

Returns:

- `run_id`
- `thread_id`
- `timeline`: normalized events sorted by sequence and timestamp

`GET /api/threads/{thread_id}/runs/{run_id}/diagnostics`

Returns:

- `run_id`
- `thread_id`
- `status`
- `metrics`: tokens, duration, tool calls, subagent counts, error counts, rollback signal
- `failure_attribution`: category, confidence, evidence, and suggested action
- `timeline`

## Failure Categories

The attribution engine intentionally starts with deterministic rules. It favors high-confidence runtime signals first:

- `CHECKPOINT_ROLLBACK`
- `USER_INTERRUPTED`
- `GUARDRAIL_DENIED`
- `LOOP_DETECTED`
- `SUBAGENT_TIMEOUT`
- `SUBAGENT_ERROR`
- `TOOL_ERROR`
- `MODEL_ERROR`
- `UNKNOWN_RUNTIME_ERROR`
- `NONE`

## Verification

Targeted tests:

```bash
uv run pytest tests/test_flowlens_timeline.py tests/test_flowlens_metrics.py tests/test_flowlens_attribution.py tests/test_thread_run_diagnostics_api.py -q
uv run ruff check packages/harness/deerflow/runtime/diagnostics app/gateway/routers/thread_runs.py tests/test_thread_run_diagnostics_api.py
```

This feature is intentionally backend-first. A future frontend can consume the diagnostics endpoint to render an AgentOps timeline, token cost panel, and root-cause summary without changing the runtime event store.
