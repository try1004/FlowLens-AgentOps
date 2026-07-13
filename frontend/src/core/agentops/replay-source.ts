import { findReplayScenario, replayScenarios } from "./fixtures";
import {
  diagnosticsResponseSchema,
  explanationResponseSchema,
  runListPageSchema,
  timelinePageSchema,
} from "./schemas";
import type { DiagnosticsSource } from "./source";
import type { ReplayFixture, TimelineItem } from "./types";

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function requireFixture(runId: string): ReplayFixture {
  const scenario = findReplayScenario(runId);
  if (!scenario) throw new Error(`Unknown Replay scenario: ${runId}`);
  return scenario.fixture;
}

export function createReplayDiagnosticsSource(
  initialScenarioId = "success",
): DiagnosticsSource {
  const initialScenario = findReplayScenario(initialScenarioId);
  const orderedScenarios = initialScenario
    ? [
        initialScenario,
        ...replayScenarios.filter((item) => item.id !== initialScenario.id),
      ]
    : replayScenarios;

  return {
    mode: "replay",
    async listRuns(input) {
      const filtered = input.status
        ? orderedScenarios.filter(
            (scenario) => scenario.fixture.run.status === input.status,
          )
        : orderedScenarios;
      const limit = input.limit ?? 50;
      return runListPageSchema.parse(
        clone({
          items: filtered
            .slice(0, limit)
            .map((scenario) => scenario.fixture.run),
          has_more: filtered.length > limit,
          next_cursor: null,
        }),
      );
    },
    async getTimeline(_threadId, runId, input = {}) {
      const fixture = requireFixture(runId);
      const afterSeq = input.afterSeq ?? 0;
      const phases = input.phases ? new Set(input.phases) : null;
      const matching = fixture.timeline.items.filter(
        (item) => item.seq > afterSeq && (!phases || phases.has(item.phase)),
      );
      const limit = input.limit ?? 200;
      const items: TimelineItem[] = matching.slice(0, limit);
      return timelinePageSchema.parse(
        clone({
          ...fixture.timeline,
          items,
          timeline: items,
          has_more: matching.length > limit,
          next_after_seq:
            matching.length > limit ? (items.at(-1)?.seq ?? null) : null,
          data_completeness: matching.length > limit ? "partial" : "complete",
        }),
      );
    },
    async getDiagnostics(_threadId, runId) {
      const fixture = requireFixture(runId);
      const timeline = fixture.timeline.items;
      return diagnosticsResponseSchema.parse(
        clone({
          ...fixture.diagnostics,
          items: timeline,
          timeline,
        }),
      );
    },
    async exportDiagnostics(threadId, runId) {
      return this.getDiagnostics(threadId, runId);
    },
    async explain(_threadId, runId, locale) {
      const fixture = requireFixture(runId);
      return explanationResponseSchema.parse({
        status: "replay",
        summary: fixture.explanations[locale],
        model: null,
        generated_at: fixture.run.updated_at,
        primary_cause: fixture.diagnostics.failure_attribution.primary_cause,
      });
    },
  };
}
