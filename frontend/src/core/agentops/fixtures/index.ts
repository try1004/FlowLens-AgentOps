import { replayFixtureSchema } from "../schemas";
import type { ReplayFixture } from "../types";

import checkpointRollback from "./checkpoint-rollback.json";
import guardrailDenied from "./guardrail-denied.json";
import mcpAuthError from "./mcp-auth-error.json";
import memoryError from "./memory-error.json";
import subagentTimeout from "./subagent-timeout.json";
import success from "./success.json";
import toolError from "./tool-error.json";

export interface ReplayScenario {
  id: string;
  label: string;
  description: string;
  primaryCause: string;
  fixture: ReplayFixture;
}

const fixtures = [
  success,
  toolError,
  subagentTimeout,
  guardrailDenied,
  checkpointRollback,
  mcpAuthError,
  memoryError,
].map((fixture) => replayFixtureSchema.parse(fixture));

export const replayScenarios: ReplayScenario[] = fixtures.map((fixture) => ({
  id: fixture.id,
  label: fixture.label,
  description: fixture.description,
  primaryCause: fixture.diagnostics.failure_attribution.primary_cause,
  fixture,
}));

export function findReplayScenario(id: string): ReplayScenario | undefined {
  return replayScenarios.find((scenario) => scenario.id === id);
}
