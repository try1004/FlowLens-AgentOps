import { beforeEach, describe, expect, test, vi } from "vitest";

import { createRemoteDiagnosticsSource } from "@/core/agentops/remote-source";
import type { AgentOpsApiError } from "@/core/agentops/remote-source";
import { createReplayDiagnosticsSource } from "@/core/agentops/replay-source";
import { fetch as fetchWithAuth } from "@/core/api/fetcher";

vi.mock("@/core/api/fetcher", () => ({
  fetch: vi.fn(),
}));

const mockedFetch = vi.mocked(fetchWithAuth);

function okJson(value: unknown): Response {
  return new Response(JSON.stringify(value), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
}

describe("RemoteDiagnosticsSource", () => {
  beforeEach(() => {
    mockedFetch.mockReset();
  });

  test("URL-encodes identifiers and parses diagnostics", async () => {
    const replay = createReplayDiagnosticsSource("tool-error");
    const diagnostics = await replay.getDiagnostics(
      "demo-thread",
      "tool-error",
    );
    mockedFetch.mockResolvedValue(okJson(diagnostics));
    const source = createRemoteDiagnosticsSource("http://gateway/");

    const result = await source.getDiagnostics("thread/a", "run b");

    expect(result.failure_attribution.primary_cause).toBe("TOOL_ERROR");
    expect(mockedFetch).toHaveBeenCalledWith(
      "http://gateway/api/threads/thread%2Fa/runs/run%20b/diagnostics",
      { method: "GET" },
    );
  });

  test("builds run list query parameters without undefined values", async () => {
    mockedFetch.mockResolvedValue(
      okJson({ items: [], has_more: false, next_cursor: null }),
    );
    const source = createRemoteDiagnosticsSource("http://gateway");

    await source.listRuns({ cursor: "next/value", status: "error", limit: 25 });

    expect(mockedFetch).toHaveBeenCalledWith(
      "http://gateway/api/agentops/runs?cursor=next%2Fvalue&status=error&limit=25",
      { method: "GET" },
    );
  });

  test("throws a safe AgentOpsApiError for non-success responses", async () => {
    mockedFetch.mockResolvedValue(
      new Response(JSON.stringify({ detail: "Run not found" }), {
        status: 404,
        headers: { "content-type": "application/json" },
      }),
    );
    const source = createRemoteDiagnosticsSource("http://gateway");

    await expect(source.getDiagnostics("thread", "missing")).rejects.toEqual(
      expect.objectContaining<Partial<AgentOpsApiError>>({
        status: 404,
        detail: "Run not found",
      }),
    );
  });
});
