import type { DiagnosticsSource } from "./source";

export async function downloadDiagnostics(
  source: DiagnosticsSource,
  threadId: string,
  runId: string,
): Promise<void> {
  const diagnostics = await source.exportDiagnostics(threadId, runId);
  const blob = new Blob([JSON.stringify(diagnostics, null, 2)], {
    type: "application/json;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  try {
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `flowlens-${runId}.json`;
    anchor.hidden = true;
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
  } finally {
    URL.revokeObjectURL(url);
  }
}
