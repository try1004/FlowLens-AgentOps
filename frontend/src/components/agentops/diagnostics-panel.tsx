import { Download, ExternalLink, FileSearch, Sparkles } from "lucide-react";
import { useState } from "react";
import type { ReactNode } from "react";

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
  headerAction,
}: {
  failure: FailureAttribution;
  threadId: string;
  runId: string;
  onEvidenceSelect: (seq: number) => void;
  headerAction?: ReactNode;
}) {
  const source = useDiagnosticsSource();
  const hasIncident = failure.primary_cause !== "NONE";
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
      className="agentops-panel h-full min-h-72 overflow-y-auto p-5 sm:p-6"
      aria-label="Root Cause"
    >
      <div className="flex items-center gap-2">
        <FileSearch
          className="size-4 text-[var(--agentops-accent)]"
          aria-hidden
        />
        <h2 className="text-sm font-semibold">Root Cause</h2>
        <span className="ml-auto">{headerAction}</span>
      </div>

      <div className="mt-5 flex items-center gap-2">
        <span
          className={`${hasIncident ? "agentops-status-danger" : "agentops-status-neutral"} rounded-md px-2 py-1 text-[10px] font-semibold uppercase`}
        >
          Rule-based
        </span>
        <span className="agentops-muted text-xs tabular-nums">
          {Math.round(failure.confidence * 100)}% confidence
        </span>
      </div>

      <p
        className={`mt-3 font-mono text-lg font-semibold break-words ${hasIncident ? "text-[var(--agentops-danger)]" : "text-[var(--agentops-accent-ink)]"}`}
      >
        {failure.primary_cause}
      </p>
      <p className="agentops-muted mt-3 text-sm leading-6">
        {failure.root_cause}
      </p>

      <div className="mt-6">
        <h3 className="agentops-eyebrow">Evidence</h3>
        <div className="mt-2 space-y-2">
          {failure.evidence.length === 0 ? (
            <p className="agentops-muted text-sm">No failure evidence.</p>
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
              className="agentops-evidence agentops-focus-ring flex w-full items-start gap-2 px-3 py-2.5 text-left disabled:opacity-60"
            >
              <ExternalLink className="mt-0.5 size-3.5 shrink-0" aria-hidden />
              <span className="min-w-0">
                <span className="block truncate font-mono text-[11px]">
                  #{evidence.seq} {evidence.event_type}
                </span>
                <span className="agentops-muted mt-1 block text-xs leading-5">
                  {evidence.summary}
                </span>
              </span>
            </button>
          ))}
        </div>
      </div>

      {failure.contributing_causes.length > 0 ? (
        <div className="mt-6">
          <h3 className="agentops-eyebrow">Contributing</h3>
          {failure.contributing_causes.map((cause) => (
            <p key={cause.category} className="mt-2 font-mono text-xs">
              {cause.category}
            </p>
          ))}
        </div>
      ) : null}

      <div className="agentops-divider mt-6 border-t pt-4">
        <h3 className="agentops-eyebrow">Suggested action</h3>
        <p className="mt-2 text-sm leading-6">{failure.suggested_action}</p>
      </div>

      {explanation ? (
        <div className="agentops-diagnostic-callout mt-5 pl-3">
          <p className="agentops-eyebrow">
            {explanation.status === "replay"
              ? "Replay explanation"
              : "Model explanation"}
          </p>
          <p className="mt-2 text-sm leading-6">{explanation.summary}</p>
        </div>
      ) : null}
      {explanationError ? (
        <p className="mt-3 text-xs text-[var(--agentops-danger)]">
          {explanationError}
        </p>
      ) : null}

      <div className="mt-6 grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={explain}
          disabled={isExplaining}
          className="agentops-control flex h-9 items-center justify-center gap-2 px-3 text-xs font-medium disabled:opacity-60"
        >
          <Sparkles className="size-3.5" aria-hidden />
          {isExplaining ? "Explaining" : "Explain"}
        </button>
        <button
          type="button"
          aria-label="Export diagnostics"
          onClick={exportRun}
          disabled={isExporting}
          className="agentops-control flex h-9 items-center justify-center gap-2 px-3 text-xs font-medium disabled:opacity-60"
        >
          <Download className="size-3.5" aria-hidden />
          {isExporting ? "Exporting" : "Export"}
        </button>
      </div>
    </aside>
  );
}
