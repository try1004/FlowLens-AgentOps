"use client";

import { AlertTriangle } from "lucide-react";
import { useMemo } from "react";

import { AgentOpsWorkspace } from "@/components/agentops";
import { QueryClientProvider } from "@/components/query-client-provider";
import { DiagnosticsSourceProvider } from "@/core/agentops/context";
import { findReplayScenario } from "@/core/agentops/fixtures";
import { createRemoteDiagnosticsSource } from "@/core/agentops/remote-source";
import { createReplayDiagnosticsSource } from "@/core/agentops/replay-source";

export function AgentOpsPage({
  requestedMode,
  scenario,
}: {
  requestedMode: "remote" | "replay";
  scenario?: string;
}) {
  const validScenario = scenario ? findReplayScenario(scenario) : undefined;
  const replayScenarioId = validScenario?.id ?? "success";
  const invalidScenario =
    requestedMode === "replay" && Boolean(scenario) && !validScenario;
  const source = useMemo(
    () =>
      requestedMode === "replay"
        ? createReplayDiagnosticsSource(replayScenarioId)
        : createRemoteDiagnosticsSource(),
    [replayScenarioId, requestedMode],
  );

  return (
    <QueryClientProvider>
      <DiagnosticsSourceProvider source={source}>
        {invalidScenario ? (
          <div
            role="status"
            className="fixed top-16 right-4 z-40 flex max-w-sm items-start gap-2 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900 shadow-sm"
          >
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            Unknown Replay scenario. Showing the healthy run instead.
          </div>
        ) : null}
        <AgentOpsWorkspace
          mode={source.mode}
          initialRunId={source.mode === "replay" ? replayScenarioId : undefined}
        />
      </DiagnosticsSourceProvider>
    </QueryClientProvider>
  );
}
