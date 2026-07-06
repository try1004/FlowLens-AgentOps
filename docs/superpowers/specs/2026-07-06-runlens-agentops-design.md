# RunLens AgentOps Design

**Date**: 2026-07-06
**Status**: Design approved, implementation plan pending user review
**Scope**: Backend-only Agent runtime observability and failure attribution

---

## 1. Goal

Build **RunLens AgentOps**, a backend observability layer for complex LangGraph-based Agent runs. The module records and queries the execution timeline of a run, summarizes runtime health metrics, and attributes failures to concrete Agent runtime stages such as model invocation, tool execution, subagent delegation, guardrail denial, loop detection, user interruption, or checkpoint rollback.

The resume-facing positioning is:

> RunLens AgentOps is a backend observability and failure attribution system for multi-tool Agent runtimes. It abstracts each Agent run into an append-only event stream, then builds timeline tracing, runtime health metrics, token/cost profiling, and root-cause diagnostics on top of that event stream.

## 2. Background

The current backend already has the core ingredients of a production-shaped Agent runtime:

- `backend/packages/harness/deerflow/agents/lead_agent/agent.py` assembles the lead Agent, model, tools, subagents, and middleware chain.
- `backend/packages/harness/deerflow/runtime/runs/worker.py::run_agent` executes the graph, publishes SSE events, manages interruption/rollback, and wires tracing metadata.
- `backend/packages/harness/deerflow/runtime/runs/manager.py` tracks run status, token counters, last messages, and persistence.
- `backend/packages/harness/deerflow/runtime/events/store/` persists run events.
- `backend/packages/harness/deerflow/subagents/executor.py` handles subagent execution and lifecycle.
- Existing tests already cover run manager behavior, stream bridge behavior, replay/golden flows, subagent contracts, token usage, guardrails, and tool errors.

The gap: when a complex Agent task fails, users and developers do not get one unified diagnostic view that answers:

1. What happened during this run, in order?
2. Which runtime component failed?
3. Was the issue caused by the model, a tool, a subagent, a policy denial, a loop, interruption, or rollback?
4. What did this run cost in latency, token usage, and tool/subagent activity?

RunLens fills that gap without rewriting the Agent or changing the primary frontend workflow.

## 3. Non-Goals

- Do not build a frontend dashboard in this phase.
- Do not replace LangSmith, Langfuse, or existing tracing integrations.
- Do not change the Agent's decision policy or prompts.
- Do not introduce a new persistence backend.
- Do not claim production-scale monitoring numbers unless we later measure them.
- Do not modify unrelated frontend, memory, sandbox, or model-provider behavior.

## 4. Recommended Approach

Use the existing run infrastructure as the source of truth:

1. Extend or normalize events already produced by `RunJournal`, `RunManager`, middleware, tool handling, and subagent execution.
2. Query persisted run events by `thread_id + run_id`.
3. Transform raw events into a typed execution timeline.
4. Aggregate timeline events into run health metrics.
5. Classify failures using a deterministic failure taxonomy.
6. Expose diagnostics through backend API endpoints.

This approach is deliberately backend-heavy. It gives the project a stronger interview story than a UI-only panel because it touches the runtime execution path, event sourcing, stream semantics, failure handling, and subagent lifecycle.

## 5. Architecture

```mermaid
flowchart LR
    User["User request"] --> Gateway["Gateway run API"]
    Gateway --> Worker["run_agent"]
    Worker --> Agent["LangGraph Agent"]
    Agent --> Model["LLM calls"]
    Agent --> Tools["Tool calls"]
    Agent --> Subagents["SubagentExecutor"]
    Agent --> Middlewares["Runtime middlewares"]

    Worker --> Journal["RunJournal"]
    Model --> Journal
    Tools --> Journal
    Subagents --> Journal
    Middlewares --> Journal

    Journal --> EventStore["RunEventStore"]
    EventStore --> Timeline["Run Timeline Builder"]
    Timeline --> Metrics["Run Health Metrics"]
    Timeline --> Attribution["Failure Attribution Engine"]
    Metrics --> API["Diagnostic API"]
    Attribution --> API
```

### 5.1 Event Collector

Responsibility: capture meaningful Agent runtime events with enough metadata to reconstruct the run.

Event groups:

- `message`: human input, assistant output, tool result, model-visible messages.
- `trace`: LLM request/response, token usage, model metadata.
- `tool`: tool call start/end/error, normalized tool name, status, duration.
- `subagent`: subagent start/end/error/timeout, subagent type, parent tool call id.
- `middleware`: guardrail denial, loop detection, summarization, safety suppression, clarification interruption.
- `lifecycle`: run created/running/completed/error/interrupted/rollback.

Initial implementation can start with the event types already available and add only the missing metadata needed for timeline and attribution. Avoid broad instrumentation until the first diagnostic API is stable.

### 5.2 Timeline Builder

Responsibility: convert raw persisted events into a stable API shape.

Timeline item fields:

```python
{
    "seq": 17,
    "timestamp": "2026-07-06T10:15:30.123Z",
    "phase": "tool",
    "event_type": "tool_error",
    "component": "bash",
    "status": "error",
    "duration_ms": 841,
    "summary": "bash failed with exit code 1",
    "metadata": {
        "tool_call_id": "call_abc",
        "is_subagent": False
    }
}
```

Ordering rules:

- Prefer persisted `seq` from `RunEventStore`.
- Use timestamp as secondary ordering only when `seq` is absent.
- Preserve raw event metadata, but return a concise top-level summary for human-facing diagnostics.

### 5.3 Failure Attribution Engine

Responsibility: classify a run's final failure mode using deterministic evidence from timeline events and run status.

Failure categories:

| Category | Evidence |
|---|---|
| `MODEL_ERROR` | LLM invocation error, provider error, missing model, normalized LLM fallback error |
| `TOOL_ERROR` | tool event with error status, exception converted by tool error middleware |
| `SUBAGENT_TIMEOUT` | subagent status timeout or task tool timeout message |
| `SUBAGENT_ERROR` | subagent failed without timeout evidence |
| `GUARDRAIL_DENIED` | guardrail middleware denial event or ToolMessage denial status |
| `LOOP_DETECTED` | loop detection hard-stop event or forced final answer after repeated tool calls |
| `USER_INTERRUPTED` | run status interrupted or abort event without rollback |
| `CHECKPOINT_ROLLBACK` | abort action rollback, rollback status, rollback event |
| `STREAM_SERIALIZATION_ERROR` | worker/serialization error while publishing stream event |
| `UNKNOWN_RUNTIME_ERROR` | run errored but no higher-confidence category matched |
| `NONE` | successful run |

Attribution output:

```python
{
    "category": "TOOL_ERROR",
    "phase": "tool",
    "confidence": 0.86,
    "root_cause": "Tool bash failed during execution.",
    "evidence": [
        {"seq": 18, "event_type": "tool_error", "summary": "exit code 1"}
    ],
    "suggested_action": "Inspect tool arguments, sandbox path mapping, and command exit output."
}
```

Rule priority:

1. User interruption and checkpoint rollback, because they describe intentional lifecycle transitions.
2. Guardrail denial and loop detection, because they are explicit middleware decisions.
3. Subagent timeout/error, because they are higher-level task delegation failures.
4. Tool error.
5. Model/runtime/stream errors.
6. Unknown runtime error.
7. None.

### 5.4 Run Health Metrics

Responsibility: summarize operational quality and cost signals for one run.

Metrics:

- `duration_ms`
- `first_event_latency_ms`
- `llm_call_count`
- `tool_call_count`
- `tool_error_count`
- `subagent_count`
- `subagent_error_count`
- `total_input_tokens`
- `total_output_tokens`
- `total_tokens`
- `lead_agent_tokens`
- `subagent_tokens`
- `middleware_tokens`
- `message_count`
- `rollback_performed`
- `final_status`
- `failure_category`

Prefer counters already maintained by `RunManager` and `RunJournal` when available. Derive missing counters from timeline events.

### 5.5 Diagnostic API

Add backend endpoints under the existing thread run API namespace:

```text
GET /api/threads/{thread_id}/runs/{run_id}/timeline
GET /api/threads/{thread_id}/runs/{run_id}/diagnostics
```

`timeline` response:

```python
{
    "thread_id": "thread_123",
    "run_id": "run_456",
    "events": [...],
    "count": 42
}
```

`diagnostics` response:

```python
{
    "thread_id": "thread_123",
    "run_id": "run_456",
    "status": "error",
    "timeline": {"count": 42},
    "metrics": {...},
    "failure": {...}
}
```

The API should be useful without a frontend panel. This lets the project be demonstrated through curl, FastAPI docs, and tests.

## 6. Data Flow

1. User creates or streams a run through Gateway.
2. `run_agent` creates runtime context, attaches journal callbacks, executes the LangGraph Agent, and publishes stream chunks.
3. Model, tool, middleware, and subagent events are written to `RunEventStore`.
4. A diagnostic request loads events for `thread_id + run_id`.
5. Timeline builder normalizes and sorts events.
6. Metrics aggregator summarizes quality and cost signals.
7. Attribution engine classifies the result and attaches evidence.
8. API returns timeline or diagnostics.

## 7. Error Handling

- Missing run: return 404 with a generic not-found message.
- Missing event store: return an empty timeline plus metrics available from `RunManager` when possible.
- Malformed event metadata: keep the event, mark its summary as `"Malformed event metadata"`, and continue.
- Unknown event type: include it with `phase="unknown"` so future event types do not break diagnostics.
- Attribution ties: choose the highest-priority category and include lower-priority evidence in metadata.
- Successful run with tool errors that were recovered: final category remains `NONE`, but metrics still report `tool_error_count > 0`.

## 8. Testing Strategy

Targeted tests:

- Timeline builder preserves `seq` ordering and maps known event categories to phases.
- Timeline builder tolerates unknown event types and malformed metadata.
- Metrics aggregator counts LLM calls, tools, subagents, token usage, errors, and rollback flags.
- Attribution engine returns each failure category from a minimal event fixture.
- Attribution engine prefers rollback/interrupt over lower-level errors when both appear.
- Diagnostic API returns typed timeline and diagnostics responses for a fake run event store.
- Empty run event list returns stable empty diagnostics rather than crashing.

Relevant existing tests to use as anchors:

- `backend/tests/test_run_event_store.py`
- `backend/tests/test_run_manager.py`
- `backend/tests/test_stream_bridge.py`
- `backend/tests/test_subagent_status_contract.py`
- `backend/tests/test_tool_error_handling_middleware.py`
- `backend/tests/test_guardrail_middleware.py`
- `backend/tests/test_replay_golden.py`

## 9. Resume Version

**RunLens AgentOps -- 面向多工具 Agent 的运行观测与故障归因系统**

- **项目介绍**：面向复杂任务型 Agent 的后端可观测系统，围绕 LangGraph Agent Runtime 构建运行事件采集、执行时间线、失败归因、Token 成本统计与子 Agent 生命周期诊断能力，用于提升多工具 Agent 任务的可调试性、稳定性和工程可维护性。
- **技术栈**：Python、FastAPI、LangGraph、LangChain、SSE、Middleware、RunJournal、EventStore、Subagent、Sandbox、Pytest
- **Agent Runtime 运行观测设计**：基于 LangGraph 执行链路扩展运行观测能力，围绕 `run_id / thread_id` 记录模型调用、工具调用、流式输出、子 Agent 调度、异常状态与结束结果，将一次复杂 Agent 任务抽象为可追踪、可分析、可恢复的运行过程。
- **Append-only 事件溯源模型**：设计面向 Agent Runtime 的事件流结构，复用并扩展 RunJournal / RunEventStore，将 human input、LLM response、tool call、tool result、subagent status、error、rollback 等关键节点沉淀为结构化事件，避免仅依赖 checkpoint 导致历史压缩后诊断信息丢失。
- **执行时间线与诊断 API**：设计 Run Timeline 查询接口，支持按 `thread_id + run_id` 聚合一次任务的完整执行链路，输出事件顺序、组件来源、耗时、状态与关键 metadata，为复杂任务调试提供类似轻量级 Agent trace 的后端能力。
- **失败归因引擎设计**：构建 Agent 失败类型 taxonomy，将异常归类为 `MODEL_ERROR`、`TOOL_ERROR`、`SUBAGENT_TIMEOUT`、`GUARDRAIL_DENIED`、`LOOP_DETECTED`、`USER_INTERRUPTED`、`CHECKPOINT_ROLLBACK` 等类型，并基于事件证据生成 root cause、失败阶段和建议排查动作。
- **子 Agent 生命周期诊断**：围绕任务委派链路记录子 Agent 创建、执行、完成、失败、超时等状态，支持区分主 Agent 失败、工具失败与子 Agent 内部失败，提升多 Agent 协作场景下的问题定位效率。
- **运行质量与成本画像**：聚合单次 run 的总耗时、首事件延迟、LLM 调用次数、工具调用次数、子 Agent 数量、输入/输出 Token、错误次数与回滚状态，形成 Agent 任务健康指标，为后续模型选择、工具策略优化和成本控制提供依据。
- **测试与稳定性验证**：基于 Pytest 构建事件顺序、异常归因、指标聚合、空事件和错误事件边界测试，结合 replay / golden 思路验证运行诊断结果稳定性，避免观测链路本身引入状态不一致问题。

## 10. Interview Story

Short version:

> The original Agent runtime already had tools, memory, sandbox, subagents, streaming, and persistence, but complex failures were hard to diagnose from a single view. I designed RunLens AgentOps as a backend observability layer. It treats every Agent run as an append-only event stream, builds a chronological execution timeline, aggregates health metrics, and classifies failures with evidence. The key engineering choice was to diagnose from immutable runtime events rather than checkpoint state, because checkpoint messages can be compressed or rewritten by middleware.

Deep-dive talking points:

- Why a checkpoint is not enough for debugging long Agent conversations.
- How LangGraph `stream_mode` and Gateway SSE events differ from persisted run events.
- How middleware can convert failures into recoverable ToolMessages, which affects attribution.
- Why subagent failures need separate lifecycle events instead of being folded into generic tool errors.
- How event-sourced diagnostics make replay and regression testing easier.
- How this maps to production AgentOps concepts without depending on an external SaaS trace viewer.

## 11. Risks

- Some required events may not exist yet, so the first implementation should not overpromise complete coverage.
- Tool and subagent events may have inconsistent metadata shapes; timeline normalization must tolerate partial data.
- Attribution rules are deterministic heuristics, not an ML classifier; the API should expose evidence and confidence.
- If events are emitted both to SSE and event store, tests must guard against ordering drift and duplicate counting.
- Adding instrumentation to hot paths can increase overhead; implementation should prefer existing journal callbacks and lightweight metadata.

## 12. Implementation Plan Scope

The implementation plan should be split into small backend tasks:

1. Define timeline and diagnostics schemas.
2. Build timeline normalization from run events.
3. Build metrics aggregation.
4. Build failure attribution rules.
5. Add diagnostic API endpoints.
6. Add targeted unit tests and minimal integration tests.
7. Update backend docs and resume project notes.

Frontend dashboard, large-scale benchmarking, and external tracing integrations are deferred.
