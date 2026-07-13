# Changelog

All notable FlowLens AgentOps changes are documented here.

## [0.1.0] - Unreleased

### Added

- Append-only diagnostic events for Tool, Subagent, Checkpoint rollback, MCP session/tool/OAuth, and Memory injection/update paths.
- Redacted Timeline, Metrics, deterministic failure Attribution, completeness, warnings, export, and optional explanation contracts.
- User-scoped AgentOps run index and owner-checked Timeline/Diagnostics APIs.
- Shared React dashboard with Remote and Replay data sources.
- Seven synthetic Replay scenarios and a no-key Vite static build.
- Responsive Run Explorer drawer, Timeline/Root Cause views, event details, and JSON export.
- FlowLens-focused backend, frontend, contract, responsive, and browser tests.
- Deterministic benchmark, tracked-file secret scanner, Docker Replay packaging, CI, and GitHub Pages workflows.
- English and Chinese project guides plus architecture, event, attribution, and demo documentation.

### Security

- Recursive credential and raw-memory redaction before API, export, and optional LLM explanation boundaries.
- Safe handling for unknown events, malformed metadata, partial data, and degraded EventStore reads.
- Exact path/value allowlisting for known upstream test placeholders in the release secret scanner.

### Attribution

- Preserves the ByteDance DeerFlow MIT License, copyright notices, and upstream history.
- Separates DeerFlow runtime capabilities from FlowLens diagnostic additions in README and NOTICE.
