import type { z } from "zod";

import type {
  attributionEvidenceSchema,
  dataCompletenessSchema,
  diagnosticsResponseSchema,
  explanationResponseSchema,
  failureAttributionSchema,
  runListPageSchema,
  runMetricsSchema,
  runStatusSchema,
  runSummarySchema,
  replayFixtureSchema,
  timelineItemSchema,
  timelinePageSchema,
  timelinePhaseSchema,
  timelineStatusSchema,
} from "./schemas";

export type AttributionEvidence = z.infer<typeof attributionEvidenceSchema>;
export type DataCompleteness = z.infer<typeof dataCompletenessSchema>;
export type DiagnosticsResponse = z.infer<typeof diagnosticsResponseSchema>;
export type ExplanationResponse = z.infer<typeof explanationResponseSchema>;
export type ReplayFixture = z.infer<typeof replayFixtureSchema>;
export type FailureAttribution = z.infer<typeof failureAttributionSchema>;
export type RunListPage = z.infer<typeof runListPageSchema>;
export type RunMetrics = z.infer<typeof runMetricsSchema>;
export type RunStatus = z.infer<typeof runStatusSchema>;
export type RunSummary = z.infer<typeof runSummarySchema>;
export type TimelineItem = z.infer<typeof timelineItemSchema>;
export type TimelinePage = z.infer<typeof timelinePageSchema>;
export type TimelinePhase = z.infer<typeof timelinePhaseSchema>;
export type TimelineStatus = z.infer<typeof timelineStatusSchema>;
