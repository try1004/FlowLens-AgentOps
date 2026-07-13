import { Download, ExternalLink, FileSearch, Sparkles } from "lucide-react";
import { useState } from "react";

import { useDiagnosticsSource } from "@/core/agentops/context";
import { downloadDiagnostics } from "@/core/agentops/export";
import type {
  ExplanationResponse,
  FailureAttribution,
} from "@/core/agentops/types";

export function DiagnosticsPanel({
  failure,
  threadId,
  runId,
  onEvidenceSelect,
}: {
  failure: FailureAttribution;
  threadId: string;
  runId: string;
  onEvidenceSelect: (seq: number) => void;
}) {
  const source = useDiagnosticsSource();
  const [explanation, setExplanation] = useState<ExplanationResponse | null>(
    null,
  );
  const [explanationError, setExplanationError] = useState<string | null>(null);
  const [isExplaining, setIsExplaining] = useState(false);
  const [isExporting, setIsExporting] = useState(false);

  async function explain() {
    setIsExplaining(true);
    setExplanationError(null);
    try {
      setExplanation(await source.explain(threadId, runId, "en"));
    } catch (error) {
      setExplanationError(
        error instanceof Error ? error.message : "Explanation failed",
      );
    } finally {
      setIsExplaining(false);
    }
  }

  async function exportRun() {
    setIsExporting(true);
    try {
      await downloadDiagnostics(source, threadId, runId);
    } finally {
      setIsExporting(false);
    }
  }

  return (
    <aside
      className="bg-background h-full min-h-72 overflow-y-auto p-5"
      aria-label="Root Cause"
    >
      <div className="flex items-center gap-2">
        <FileSearch
          className="size-4 text-cyan-700 dark:text-cyan-300"
          aria-hidden
        />
        <h2 className="text-sm font-semibold">Root Cause</h2>
      </div>

      <div className="mt-5 flex items-center gap-2">
        <span className="bg-muted rounded px-2 py-1 text-[10px] font-semibold uppercase">
          Rule-based
        </span>
        <span className="text-muted-foreground text-xs tabular-nums">
          {Math.round(failure.confidence * 100)}% confidence
        </span>
      </div>

      <p className="mt-3 font-mono text-lg font-semibold break-words text-cyan-800 dark:text-cyan-200">
        {failure.primary_cause}
      </p>
      <p className="text-muted-foreground mt-3 text-sm leading-6">
        {failure.root_cause}
      </p>

      <div className="mt-6">
        <h3 className="text-muted-foreground text-[11px] font-medium uppercase">
          Evidence
        </h3>
        <div className="mt-2 space-y-2">
          {failure.evidence.length === 0 ? (
            <p className="text-muted-foreground text-sm">
              No failure evidence.
            </p>
          ) : null}
          {failure.evidence.map((evidence) => (
            <button
              key={`${evidence.seq}-${evidence.event_type}`}
              type="button"
              disabled={evidence.seq === null}
              aria-label={`Evidence event ${evidence.seq ?? "unknown"}`}
              onClick={() =>
                evidence.seq !== null && onEvidenceSelect(evidence.seq)
              }
              className="hover:bg-muted flex w-full items-start gap-2 rounded-md border px-3 py-2.5 text-left disabled:opacity-60"
            >
              <ExternalLink className="mt-0.5 size-3.5 shrink-0" aria-hidden />
              <span className="min-w-0">
                <span className="block truncate font-mono text-[11px]">
                  #{evidence.seq} {evidence.event_type}
                </span>
                <span className="text-muted-foreground mt-1 block text-xs leading-5">
                  {evidence.summary}
                </span>
              </span>
            </button>
          ))}
        </div>
      </div>

      {failure.contributing_causes.length > 0 ? (
        <div className="mt-6">
          <h3 className="text-muted-foreground text-[11px] font-medium uppercase">
            Contributing
          </h3>
          {failure.contributing_causes.map((cause) => (
            <p key={cause.category} className="mt-2 font-mono text-xs">
              {cause.category}
            </p>
          ))}
        </div>
      ) : null}

      <div className="mt-6 border-t pt-4">
        <h3 className="text-muted-foreground text-[11px] font-medium uppercase">
          Suggested action
        </h3>
        <p className="mt-2 text-sm leading-6">{failure.suggested_action}</p>
      </div>

      {explanation ? (
        <div className="mt-5 border-l-2 border-cyan-600 pl-3">
          <p className="text-muted-foreground text-[11px] font-medium uppercase">
            {explanation.status === "replay"
              ? "Replay explanation"
              : "Model explanation"}
          </p>
          <p className="mt-2 text-sm leading-6">{explanation.summary}</p>
        </div>
      ) : null}
      {explanationError ? (
        <p className="mt-3 text-xs text-red-700">{explanationError}</p>
      ) : null}

      <div className="mt-6 grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={explain}
          disabled={isExplaining}
          className="hover:bg-muted flex h-9 items-center justify-center gap-2 rounded-md border px-3 text-xs font-medium disabled:opacity-60"
        >
          <Sparkles className="size-3.5" aria-hidden />
          {isExplaining ? "Explaining" : "Explain"}
        </button>
        <button
          type="button"
          aria-label="Export diagnostics"
          onClick={exportRun}
          disabled={isExporting}
          className="hover:bg-muted flex h-9 items-center justify-center gap-2 rounded-md border px-3 text-xs font-medium disabled:opacity-60"
        >
          <Download className="size-3.5" aria-hidden />
          {isExporting ? "Exporting" : "Export"}
        </button>
      </div>
    </aside>
  );
}
