import { fetch as fetchWithAuth } from "@/core/api/fetcher";
import { getBackendBaseURL } from "@/core/config";

import {
  diagnosticsResponseSchema,
  explanationResponseSchema,
  runListPageSchema,
  timelinePageSchema,
} from "./schemas";
import type { DiagnosticsSource } from "./source";

export class AgentOpsApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly detail: string,
  ) {
    super(`AgentOps request failed (${status}): ${detail}`);
    this.name = "AgentOpsApiError";
  }
}

function joinUrl(baseUrl: string, path: string): string {
  return `${baseUrl.replace(/\/+$/, "")}${path}`;
}

async function safeErrorDetail(response: Response): Promise<string> {
  try {
    const value = (await response.json()) as { detail?: unknown };
    if (typeof value.detail === "string" && value.detail.trim()) {
      return value.detail.slice(0, 240);
    }
  } catch {
    // The status code remains sufficient when the body is not JSON.
  }
  return response.statusText || "Request failed";
}

async function requestJson(url: string, init: RequestInit): Promise<unknown> {
  const response = await fetchWithAuth(url, init);
  if (!response.ok) {
    throw new AgentOpsApiError(
      response.status,
      await safeErrorDetail(response),
    );
  }
  return response.json();
}

function runPath(threadId: string, runId: string): string {
  return `/api/threads/${encodeURIComponent(threadId)}/runs/${encodeURIComponent(runId)}`;
}

export function createRemoteDiagnosticsSource(
  baseUrl = getBackendBaseURL(),
): DiagnosticsSource {
  return {
    mode: "remote",
    async listRuns(input) {
      const search = new URLSearchParams();
      if (input.cursor) search.set("cursor", input.cursor);
      if (input.status) search.set("status", input.status);
      if (input.limit !== undefined) search.set("limit", String(input.limit));
      const query = search.size > 0 ? `?${search.toString()}` : "";
      const value = await requestJson(
        joinUrl(baseUrl, `/api/agentops/runs${query}`),
        { method: "GET" },
      );
      return runListPageSchema.parse(value);
    },
    async getTimeline(threadId, runId, input = {}) {
      const search = new URLSearchParams();
      if (input.afterSeq !== undefined) {
        search.set("after_seq", String(input.afterSeq));
      }
      if (input.limit !== undefined) search.set("limit", String(input.limit));
      for (const phase of input.phases ?? []) search.append("phase", phase);
      const query = search.size > 0 ? `?${search.toString()}` : "";
      const value = await requestJson(
        joinUrl(baseUrl, `${runPath(threadId, runId)}/timeline${query}`),
        { method: "GET" },
      );
      return timelinePageSchema.parse(value);
    },
    async getDiagnostics(threadId, runId) {
      const value = await requestJson(
        joinUrl(baseUrl, `${runPath(threadId, runId)}/diagnostics`),
        { method: "GET" },
      );
      return diagnosticsResponseSchema.parse(value);
    },
    async exportDiagnostics(threadId, runId) {
      const value = await requestJson(
        joinUrl(baseUrl, `${runPath(threadId, runId)}/diagnostics/export`),
        { method: "GET" },
      );
      return diagnosticsResponseSchema.parse(value);
    },
    async explain(threadId, runId, locale) {
      const value = await requestJson(
        joinUrl(baseUrl, `${runPath(threadId, runId)}/explanation`),
        {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ locale }),
        },
      );
      return explanationResponseSchema.parse(value);
    },
  };
}
