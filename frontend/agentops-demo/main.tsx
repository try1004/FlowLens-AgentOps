import "@/styles/globals.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { AgentOpsWorkspace } from "@/components/agentops";
import { QueryClientProvider } from "@/components/query-client-provider";
import { DiagnosticsSourceProvider } from "@/core/agentops/context";
import { createReplayDiagnosticsSource } from "@/core/agentops/replay-source";

const root = document.getElementById("root");
if (!root) throw new Error("AgentOps demo root element is missing");

const source = createReplayDiagnosticsSource();

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider>
      <DiagnosticsSourceProvider source={source}>
        <AgentOpsWorkspace mode="replay" initialRunId="success" />
      </DiagnosticsSourceProvider>
    </QueryClientProvider>
  </StrictMode>,
);
