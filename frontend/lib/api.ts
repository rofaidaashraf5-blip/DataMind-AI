"use client";

import { getSessionId } from "./session";
import type { AgentResult, AppConfig, Conversation, Dataset, Message, Profile, ReportItem } from "./types";

const base = "";

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(base + path, {
    ...init,
    headers: { "X-Session-Id": getSessionId(), ...(init.headers || {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || body.message || detail;
    } catch {
      /* keep status text */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return (await res.json()) as T;
}

export const api = {
  config: () => request<AppConfig>("/api/config"),

  listDatasets: () => request<{ datasets: Dataset[] }>("/api/datasets"),
  getDataset: (id: string) => request<{ dataset: Dataset; profile: Profile }>(`/api/datasets/${id}`),
  preview: (id: string, limit = 25) =>
    request<{ columns: string[]; rows: Record<string, unknown>[]; total_rows: number }>(`/api/datasets/${id}/preview?limit=${limit}`),
  loadDemo: () => request<{ dataset: Dataset; profile: Profile; created: boolean }>("/api/datasets/demo", { method: "POST" }),
  deleteDataset: (id: string) => request<{ deleted: boolean }>(`/api/datasets/${id}`, { method: "DELETE" }),

  uploadDataset: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ dataset: Dataset; profile: Profile }>("/api/datasets/upload", { method: "POST", body: form });
  },
  uploadDocument: async (file: File, datasetId?: string) => {
    const form = new FormData();
    form.append("file", file);
    const q = datasetId ? `?dataset_id=${datasetId}` : "";
    return request<{ document: { document_id: string; chunks: number; embedder: string } }>(`/api/documents/upload${q}`, { method: "POST", body: form });
  },

  conversations: () => request<{ conversations: Conversation[] }>("/api/conversations"),
  conversation: (id: string) =>
    request<{ conversation: Conversation; messages: Message[]; runs: { id: string; request: string; status: string; duration_ms: number; created_at: string }[] }>(
      `/api/conversations/${id}`,
    ),
  reports: () => request<{ reports: ReportItem[] }>("/api/reports"),
  reportDownloadUrl: (id: string, format: string) => `/api/reports/${id}/download?format=${format}`,
  downloadReport: async (id: string, format: string, fallbackName = "report") => {
    // A plain link would be a browser navigation and could not send the session
    // header, so the file is fetched with the header the rest of the app uses and
    // saved from a blob under the filename the API returned.
    const res = await fetch(api.reportDownloadUrl(id, format), {
      headers: { "X-Session-Id": getSessionId() },
      cache: "no-store",
    });
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const body = await res.json();
        detail = body.detail || body.message || detail;
      } catch {
        /* keep status text */
      }
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    const blob = await res.blob();
    const filename = filenameFromDisposition(res.headers.get("Content-Disposition")) || `${fallbackName.replace(/[^\w.-]+/g, "_").slice(0, 60) || "report"}.${format}`;
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  },
};

function filenameFromDisposition(header: string | null): string | null {
  if (!header) return null;
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(header);
  if (encoded) {
    try {
      return decodeURIComponent(encoded[1]);
    } catch {
      /* fall through to the plain form */
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(header);
  return plain ? plain[1] : null;
}

export async function runAgent(payload: { request: string; dataset_id?: string | null; conversation_id?: string | null }): Promise<AgentResult> {
  return request<AgentResult>("/api/agent/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export type StreamEvent =
  | { type: "start"; provider: string; mode: string }
  | { type: "conversation"; conversation_id: string }
  | { type: "node"; node: string; tool?: string; status?: string; summary?: string; reason?: string; duration_ms?: number; plan?: unknown }
  | { type: "result"; [key: string]: unknown }
  | { type: "saved"; run_id: string; conversation_id: string }
  | { type: "error"; error: string };

export async function streamAgent(
  payload: { request: string; dataset_id?: string | null; conversation_id?: string | null },
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch("/api/agent/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Session-Id": getSessionId() },
    body: JSON.stringify(payload),
    signal,
  });
  if (!res.ok || !res.body) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || body.message || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    for (const part of parts) {
      const line = part.split("\n").find((l) => l.startsWith("data: "));
      if (!line) continue;
      const raw = line.slice(6);
      if (raw === "[DONE]") return;
      try {
        onEvent(JSON.parse(raw) as StreamEvent);
      } catch {
        /* ignore malformed frames */
      }
    }
  }
}
