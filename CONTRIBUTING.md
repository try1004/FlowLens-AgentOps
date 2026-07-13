# Contributing to FlowLens AgentOps

Thank you for improving FlowLens AgentOps. This repository is based on
[ByteDance DeerFlow](https://github.com/bytedance/deer-flow), so changes should
preserve both the upstream runtime boundaries and the FlowLens diagnostic
contracts.

## Development Setup

Requirements: Python 3.12, uv, Node.js 22, pnpm 10.26.2, and optionally Docker.

```bash
git clone https://github.com/try1004/FlowLens-AgentOps.git
cd FlowLens-AgentOps
cd backend && uv sync --frozen && cd ..
cd frontend && corepack enable && pnpm install --frozen-lockfile && cd ..
```

Run the no-key UI while developing:

```bash
cd frontend
pnpm agentops:demo:dev
```

## Verification

Use the narrowest relevant test first, then run the release-facing gate:

```bash
make flowlens-check
python scripts/check_flowlens_secrets.py
```

Frontend component changes should include Vitest/Testing Library coverage.
Responsive or workflow changes should include Playwright coverage. Runtime and
diagnostic behavior changes should follow test-driven development with focused
Pytest tests and Ruff checks.

## Event Extension Rules

1. Keep RunEvent append-only and preserve monotonic `seq` within a run.
2. Put diagnostic extension fields in metadata: `schema_version`, `span_id`,
   `parent_span_id`, `component`, `status`, `duration_ms`, and `error_type`.
3. Reuse a stable span across start/end/error events and point nested work to
   its parent span.
4. Never record Authorization headers, cookies, OAuth tokens, API keys,
   passwords, client secrets, raw memory, or copied user prompts.
5. Add normalization, redaction, Metrics deduplication, and attribution tests
   when a new event can affect public diagnostics.
6. Preserve unknown events rather than silently dropping them.

## Attribution Rules

Core classification must remain deterministic and evidence-based. An LLM may
explain a completed rule result but cannot choose or modify `primary_cause`.
Changes to priority require a regression fixture that contains simultaneous
candidate causes and asserts both primary and contributing results.

## Pull Requests

- Keep each commit reviewable and scoped.
- Explain whether a change belongs to DeerFlow runtime behavior or the FlowLens
  read-only diagnostic layer.
- Include commands and exact results used for verification.
- Do not commit `.env`, local databases, Playwright traces, user memory, tokens,
  generated dependency folders, or private run exports.
- Preserve `LICENSE`, `NOTICE`, upstream copyright, and Git history.

For changes intended for the upstream runtime rather than FlowLens, also review
the [DeerFlow contribution process](https://github.com/bytedance/deer-flow/blob/main/CONTRIBUTING.md).
