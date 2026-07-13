# FlowLens Event Schema

## Raw RunEvent

FlowLens preserves the existing storage contract:

| Field                  | Meaning                                                      |
| ---------------------- | ------------------------------------------------------------ |
| `thread_id` / `run_id` | Run ownership and lookup identity                            |
| `seq`                  | Monotonic event sequence within a run                        |
| `event_type`           | Stable event name                                            |
| `category`             | Existing RunEvent category                                   |
| `content`              | Bounded event summary input; never a reason to store secrets |
| `metadata`             | Backward-compatible diagnostic extension fields              |
| `created_at`           | Event timestamp                                              |

Recommended metadata fields are `schema_version`, `span_id`, `parent_span_id`,
`component`, `status`, `duration_ms`, and `error_type`. Producers may add
privacy-safe dimensions such as MCP server/tool names or memory character counts.

## Instrumented Families

| Area          | Event types                                                                                                                                                                           |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Run           | `run.start`, `run.end`, `run.error`                                                                                                                                                   |
| Model/message | `llm.human.input`, `llm.ai.response`, `llm.error`, `llm.tool.result`                                                                                                                  |
| Tool          | `tool.start`, `tool.end`, `tool.error`, `tool.result`                                                                                                                                 |
| Subagent      | `subagent.start`, `subagent.end`, `subagent.error`, `subagent.timeout`, `subagent.cancelled`                                                                                          |
| Middleware    | `middleware:guardrail`, loop/safety/summarization events already emitted by middleware                                                                                                |
| Checkpoint    | `checkpoint.rollback.start`, `checkpoint.rollback.end`, `checkpoint.rollback.error`                                                                                                   |
| MCP           | `mcp.session.start`, `mcp.session.reused`, `mcp.session.error`, `mcp.tool.start`, `mcp.tool.end`, `mcp.tool.error`, `mcp.oauth.refresh`, `mcp.oauth.error`                            |
| Memory        | `memory.inject.start`, `memory.inject.end`, `memory.inject.skipped`, `memory.inject.error`, `memory.update.queued`, `memory.update.start`, `memory.update.end`, `memory.update.error` |

## TimelineItem

Normalized items expose:

```text
seq, timestamp, phase, event_type, component, status, summary,
duration_ms, span_id, parent_span_id, malformed, metadata
```

`phase` is one of `message`, `model`, `tool`, `subagent`, `middleware`,
`runtime`, `mcp`, `memory`, or `unknown`. `status` is `pending`, `running`,
`success`, `error`, `skipped`, or `unknown`.

## Correlation and Deduplication

Start/end/error events for one operation should share a stable `span_id`.
Nested work points to the caller through `parent_span_id`, for example Lead Agent
to task tool to Subagent to inner tool. Metrics deduplicate by span. Legacy events
without a span use `seq:event_type` as a deterministic fallback key.

## Privacy Contract

Do not emit raw Authorization or Cookie headers, OAuth tokens, API keys,
passwords, client secrets, environment variables, user memory, or copied prompts.
The response layer additionally redacts sensitive keys recursively and masks
Bearer/OpenAI-key-shaped strings. Safe MCP metadata includes server, transport,
tool, reuse status, duration, and error type. Safe Memory metadata includes
enabled/skipped status, character counts, queue delay, and error type.

## Compatibility

New event types must degrade to `phase=unknown` until a normalizer is added.
Malformed metadata must not abort Timeline construction. Schema evolution stays
in metadata for v0.1 so existing RunEventStore implementations need no breaking
database migration.
