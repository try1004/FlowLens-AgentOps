"use client";

import { useQuery } from "@tanstack/react-query";

import { useDiagnosticsSource } from "./context";
import type { TimelinePhase } from "./types";

const RUNNING_STATUSES = new Set(["pending", "running"]);

export function useAgentOpsRuns(input: {
  cursor?: string;
  status?: string;
  limit?: number;
}) {
  const source = useDiagnosticsSource();
  return useQuery({
    queryKey: ["agentops", source.mode, "runs", input],
    queryFn: () => source.listRuns(input),
    refetchInterval: source.mode === "remote" ? 2000 : false,
  });
}

export function useRunTimeline(
  threadId: string | undefined,
  runId: string | undefined,
  input: { phases?: TimelinePhase[]; limit?: number } = {},
  runStatus?: string,
) {
  const source = useDiagnosticsSource();
  return useQuery({
    queryKey: ["agentops", source.mode, "timeline", threadId, runId, input],
    queryFn: () => source.getTimeline(threadId!, runId!, input),
    enabled: Boolean(threadId && runId),
    refetchInterval:
      source.mode === "remote" &&
      runStatus !== undefined &&
      RUNNING_STATUSES.has(runStatus)
        ? 2000
        : false,
  });
}

export function useRunDiagnostics(
  threadId: string | undefined,
  runId: string | undefined,
  runStatus?: string,
) {
  const source = useDiagnosticsSource();
  return useQuery({
    queryKey: ["agentops", source.mode, "diagnostics", threadId, runId],
    queryFn: () => source.getDiagnostics(threadId!, runId!),
    enabled: Boolean(threadId && runId),
    refetchInterval:
      source.mode === "remote" &&
      runStatus !== undefined &&
      RUNNING_STATUSES.has(runStatus)
        ? 2000
        : false,
  });
}
