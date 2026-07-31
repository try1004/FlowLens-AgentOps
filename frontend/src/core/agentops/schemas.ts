import { z } from "zod";

const SENSITIVE_KEY_PATTERN =
  /(?:authorization|cookie|password|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|memory[_-]?(?:text|content|value)|raw[_-]?memory)/i;

function findSensitiveKey(value: unknown, path = "metadata"): string | null {
  if (Array.isArray(value)) {
    for (let index = 0; index < value.length; index += 1) {
      const match = findSensitiveKey(value[index], `${path}[${index}]`);
      if (match) return match;
    }
    return null;
  }
  if (value === null || typeof value !== "object") return null;

  for (const [key, nestedValue] of Object.entries(value)) {
    const keyPath = `${path}.${key}`;
    if (SENSITIVE_KEY_PATTERN.test(key)) return keyPath;
    const match = findSensitiveKey(nestedValue, keyPath);
    if (match) return match;
  }
  return null;
}

export const safeMetadataSchema = z
  .record(z.unknown())
  .superRefine((metadata, context) => {
    const sensitiveKey = findSensitiveKey(metadata);
    if (sensitiveKey) {
      context.addIssue({
        code: z.ZodIssueCode.custom,
        message: `Sensitive metadata key is not allowed: ${sensitiveKey}`,
      });
    }
  });

export const timelinePhaseSchema = z.enum([
  "message",
  "model",
  "tool",
  "subagent",
  "middleware",
  "runtime",
  "mcp",
  "memory",
  "unknown",
]);

export const timelineStatusSchema = z.enum([
  "pending",
  "running",
  "success",
  "error",
  "skipped",
  "unknown",
]);

export const dataCompletenessSchema = z.enum([
  "complete",
  "partial",
  "degraded",
]);

export const runStatusSchema = z.enum([
  "pending",
  "running",
  "success",
  "error",
  "timeout",
  "interrupted",
]);

export const runSummarySchema = z
  .object({
    run_id: z.string().min(1),
    thread_id: z.string().min(1),
    status: runStatusSchema,
    created_at: z.string(),
    updated_at: z.string(),
    model_name: z.string().nullable(),
    total_tokens: z.number().int().nonnegative(),
    llm_call_count: z.number().int().nonnegative(),
    message_count: z.number().int().nonnegative(),
    diagnostic_category: z.string().nullable().optional(),
  })
  .strict();

export const runListPageSchema = z
  .object({
    items: z.array(runSummarySchema),
    has_more: z.boolean(),
    next_cursor: z.string().nullable(),
  })
  .passthrough();

export const timelineItemSchema = z
  .object({
    seq: z.number().int().nonnegative(),
    timestamp: z.string(),
    phase: timelinePhaseSchema,
    event_type: z.string().min(1),
    component: z.string(),
    status: timelineStatusSchema,
    summary: z.string(),
    duration_ms: z.number().nonnegative().nullable(),
    span_id: z.string().nullable(),
    parent_span_id: z.string().nullable(),
    malformed: z.boolean(),
    metadata: safeMetadataSchema,
  })
  .strict();

export const diagnosticWarningSchema = z
  .object({
    code: z.string(),
    message: z.string(),
    seq: z.number().int().nullable().optional(),
  })
  .strict();

export const timelinePageSchema = z
  .object({
    run_id: z.string().optional(),
    thread_id: z.string().optional(),
    items: z.array(timelineItemSchema),
    timeline: z.array(timelineItemSchema).optional(),
    has_more: z.boolean(),
    next_after_seq: z.number().int().nullable(),
    data_completeness: dataCompletenessSchema,
    warnings: z.array(diagnosticWarningSchema),
  })
  .passthrough();

export const runMetricsSchema = z
  .object({
    duration_ms: z.number().nullable(),
    total_events: z.number().int().nonnegative(),
    total_tokens: z.number().int().nonnegative(),
    tool_calls: z.number().int().nonnegative(),
    errors: z.number().int().nonnegative(),
    total_input_tokens: z.number().int().nonnegative().optional(),
    total_output_tokens: z.number().int().nonnegative().optional(),
    llm_call_count: z.number().int().nonnegative().optional(),
    lead_agent_tokens: z.number().int().nonnegative().optional(),
    subagent_tokens: z.number().int().nonnegative().optional(),
    middleware_tokens: z.number().int().nonnegative().optional(),
    message_count: z.number().int().nonnegative().optional(),
    tool_call_count: z.number().int().nonnegative(),
    tool_error_count: z.number().int().nonnegative(),
    subagent_count: z.number().int().nonnegative(),
    subagent_error_count: z.number().int().nonnegative(),
    rollback_performed: z.boolean(),
    final_status: z.string(),
    failure_category: z.string(),
    data_completeness: dataCompletenessSchema,
    first_event_latency_ms: z.number().nullable(),
  })
  .strict();

export const attributionEvidenceSchema = z
  .object({
    seq: z.number().int().nullable(),
    event_type: z.string(),
    summary: z.string(),
    span_id: z.string().nullable().optional(),
    parent_span_id: z.string().nullable().optional(),
  })
  .strict();

const causeMatchSchema = z
  .object({
    category: z.string(),
    phase: timelinePhaseSchema,
    confidence: z.number().min(0).max(1),
    root_cause: z.string(),
    evidence: z.array(attributionEvidenceSchema),
    suggested_action: z.string(),
  })
  .strict();

export const failureAttributionSchema = causeMatchSchema
  .extend({
    primary_cause: z.string(),
    contributing_causes: z.array(causeMatchSchema),
  })
  .strict();

export const diagnosticsResponseSchema = timelinePageSchema
  .extend({
    run_id: z.string().min(1),
    thread_id: z.string().min(1),
    status: runStatusSchema,
    metrics: runMetricsSchema,
    failure_attribution: failureAttributionSchema,
    timeline: z.array(timelineItemSchema),
  })
  .passthrough();

export const explanationResponseSchema = z
  .object({
    status: z.enum(["success", "error", "replay"]),
    summary: z.string(),
    model: z.string().nullable(),
    generated_at: z.string(),
    primary_cause: z.string(),
  })
  .passthrough();

export const replayFixtureSchema = z
  .object({
    fixture_version: z.literal(1),
    id: z.string().min(1),
    label: z.string().min(1),
    description: z.string().min(1),
    run: runSummarySchema,
    timeline: timelinePageSchema,
    diagnostics: diagnosticsResponseSchema,
    explanations: z
      .object({
        en: z.string().min(1),
        zh: z.string().min(1),
      })
      .strict(),
  })
  .strict()
  .superRefine((fixture, context) => {
    const timelineSeqs = new Set(
      fixture.timeline.items.map((item) => item.seq),
    );
    for (const evidence of fixture.diagnostics.failure_attribution.evidence) {
      if (evidence.seq !== null && !timelineSeqs.has(evidence.seq)) {
        context.addIssue({
          code: z.ZodIssueCode.custom,
          message: `Diagnostic evidence seq ${evidence.seq} is absent from the Timeline`,
        });
      }
    }
  });
