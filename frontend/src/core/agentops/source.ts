import type {
  DiagnosticsResponse,
  ExplanationResponse,
  RunListPage,
  TimelinePage,
  TimelinePhase,
} from "./types";

export interface DiagnosticsSource {
  readonly mode: "remote" | "replay";
  listRuns(input: {
    cursor?: string;
    status?: string;
    limit?: number;
  }): Promise<RunListPage>;
  getTimeline(
    threadId: string,
    runId: string,
    input?: {
      afterSeq?: number;
      limit?: number;
      phases?: TimelinePhase[];
    },
  ): Promise<TimelinePage>;
  getDiagnostics(
    threadId: string,
    runId: string,
  ): Promise<DiagnosticsResponse>;
  exportDiagnostics(
    threadId: string,
    runId: string,
  ): Promise<DiagnosticsResponse>;
  explain(
    threadId: string,
    runId: string,
    locale: "en" | "zh",
  ): Promise<ExplanationResponse>;
}
