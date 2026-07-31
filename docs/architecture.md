# FlowLens AgentOps Architecture

## Boundary

DeerFlow remains the execution layer. FlowLens is a read-only diagnostic layer
that consumes RunRecord and append-only RunEvent data. It does not alter Agent
decisions, prompts, tool policy, checkpoints, run status, or historical events.

```mermaid
flowchart TB
    subgraph Runtime["DeerFlow runtime facts"]
        Lead["Lead Agent"]
        Sub["Subagents"]
        Tool["Tools and Sandbox"]
        MW["Middleware"]
        MCP["MCP sessions, tools, OAuth"]
        Memory["Memory inject and update"]
        Checkpoint["Checkpoint and rollback"]
    end
    Runtime --> MCPClient["MCP client + delegated token interceptor"]
    MCPClient --> AnalyticsMCP["SQLite Analytics MCP\nread-only local demo data"]
    MCPClient --> InspectorMCP["FlowLens Inspector MCP\nread-only investigation tools"]
    InspectorMCP --> Gateway
    Runtime --> Journal["RunJournal diagnostic adapters"]
    Journal --> Store["RunEventStore"]
    Store --> Redact["Recursive redaction"]
    Redact --> Normalize["Timeline normalization"]
    Normalize --> Metrics["Metrics aggregation"]
    Normalize --> Rules["Failure attribution rules"]
    Rules --> Explain["Optional constrained explainer"]
    Metrics --> Gateway["Read-only Gateway APIs"]
    Rules --> Gateway
    Explain --> Gateway
    Gateway --> Remote["RemoteDiagnosticsSource"]
    Replay["Versioned synthetic fixtures"] --> ReplaySource["ReplayDiagnosticsSource"]
    Remote --> UI["Shared AgentOps React workspace"]
    ReplaySource --> UI
```

## Runtime Fact Layer

RunJournal and focused adapters emit lightweight events for run lifecycle,
model messages, Tool calls, Subagents, middleware, rollback, MCP, and Memory.
Each event keeps the existing RunEvent contract and places diagnostic extension
fields in metadata. `span_id` and `parent_span_id` correlate nested execution.

RunEventStore is append-only from the diagnostic point of view. Checkpoint is a
restorable state snapshot; Timeline is an immutable explanation of what happened,
including rollback attempts. Rolling state back never deletes diagnostic history.

## Diagnostic Core

The core lives under `deerflow.runtime.diagnostics`:

1. **Redaction** recursively masks sensitive keys and credential-shaped strings.
2. **Timeline** maps raw event families to nine public phases and stable statuses.
3. **Metrics** uses RunRecord for authoritative counters and unique spans for event-derived counts.
4. **Attribution** evaluates ordered rules and returns primary plus contributing causes.
5. **Explainer** optionally summarizes only the already-redacted structured result.

Unknown event types are retained as `phase=unknown`. Invalid metadata receives
safe defaults and `malformed=true`. Both produce warnings instead of failing the
entire diagnostics response.

## Data Completeness

- `complete`: all requested events were available within the configured limit.
- `partial`: more events exist than returned; pagination/truncation is explicit.
- `degraded`: EventStore could not provide normal evidence and a warning explains the fallback.

Timeline defaults to 200 events and caps a page at 2,000. Full diagnostics and
export cap processing at 5,000. FlowLens never labels truncated data complete.

## Product Layer

Next.js exposes `/agentops` for Connected or Replay mode. The Vite entry renders
the same components with Replay only, enabling a static GitHub Pages build.
Both sources implement `DiagnosticsSource` and validate responses with the same
Zod schemas. Replay never polls or calls a model; Connected running runs poll at
two-second intervals and terminal runs stop polling.

## Dual MCP Boundary

MCP tool schemas may be discovered with a service token that has only
`agentops.tools.discover`. A real HTTP MCP tool invocation is intercepted by
the Runtime, which exchanges the current `user_id` and `run_id` for a short
delegated token. The server validates the token and Scope; FlowLens Inspector
then forwards the same token to Gateway, where tenant, user, and run ownership
are verified again. SQLite Analytics uses separate `analytics.*` scopes and a
SQLite authorizer in addition to SQL allowlisting. Neither service exposes a
public host port in the Docker development stack.

## Failure Isolation

- EventStore failure does not change Run state.
- Explainer failure does not change deterministic attribution.
- Unknown or malformed events do not remove neighboring evidence.
- Export repeats redaction and uses the same bounded diagnostics contract.
- Owner checks happen before a Connected run is loaded.
