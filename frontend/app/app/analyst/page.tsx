"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { AlertCircle, ArrowUp, Database, Loader2, Sparkles, Square, Wand2 } from "lucide-react";
import { api, streamAgent, type StreamEvent } from "@/lib/api";
import { getActiveDataset, setActiveDataset } from "@/lib/active";
import type { AgentResult, Dataset, Message, ProviderStatus, TraceEvent } from "@/lib/types";
import { WorkflowTimeline } from "@/components/analyst/WorkflowTimeline";
import { Charts, Findings, Limitations, RunFooter, ToolChips } from "@/components/analyst/ResultBlocks";
import { Badge, EmptyState } from "@/components/ui/Primitives";

type ChatItem = {
  id: string;
  role: "user" | "assistant";
  content: string;
  result?: AgentResult;
  trace: TraceEvent[];
  pending?: boolean;
  error?: string;
};

const STARTERS = [
  "Analyze business performance: best products, revenue trend and unusual orders",
  "Which region should we invest in next, and why?",
  "Are there anomalies in the data I should know about?",
  "Generate a report of this analysis",
];

function uid() {
  return Math.random().toString(36).slice(2);
}

function AnalystInner() {
  const params = useSearchParams();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [datasetId, setDatasetId] = useState<string | null>(null);
  const [provider, setProvider] = useState<ProviderStatus | null>(null);
  const [items, setItems] = useState<ChatItem[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [booting, setBooting] = useState(true);
  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const startedRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [ds, cfg] = await Promise.all([api.listDatasets(), api.config()]);
        if (cancelled) return;
        setDatasets(ds.datasets);
        setProvider(cfg.provider);
        const fromQuery = params.get("dataset");
        const stored = getActiveDataset();
        const chosen = ds.datasets.find((d) => d.id === fromQuery) ?? (stored ? ds.datasets.find((d) => d.id === stored.id) : undefined) ?? ds.datasets[0];
        if (chosen) {
          setDatasetId(chosen.id);
          setActiveDataset({ id: chosen.id, name: chosen.name, rows: chosen.rows, is_demo: chosen.is_demo });
        }
        const convParam = params.get("conversation");
        if (convParam) {
          const conv = await api.conversation(convParam);
          if (cancelled) return;
          setConversationId(convParam);
          setItems(
            conv.messages.map((m: Message) => ({
              id: m.id,
              role: m.role,
              content: m.content,
              trace: (m.payload?.trace as TraceEvent[]) ?? [],
              result:
                m.role === "assistant"
                  ? ({
                      conversation_id: convParam,
                      answer: m.content,
                      charts: (m.payload?.charts as AgentResult["charts"]) ?? [],
                      findings: (m.payload?.findings as AgentResult["findings"]) ?? [],
                      tables: [],
                      plan: (m.payload?.plan as AgentResult["plan"]) ?? [],
                      trace: (m.payload?.trace as TraceEvent[]) ?? [],
                      tool_calls: (m.payload?.tool_calls as AgentResult["tool_calls"]) ?? [],
                      followups: (m.payload?.followups as string[]) ?? [],
                      limitations: (m.payload?.limitations as string[]) ?? [],
                      critique: (m.payload?.critique as AgentResult["critique"]) ?? {},
                      provider: String(m.payload?.provider ?? "local"),
                      provider_mode: String(m.payload?.provider_mode ?? "local"),
                      status: "completed",
                      duration_ms: Number(m.payload?.duration_ms ?? 0),
                    } as AgentResult)
                  : undefined,
            })),
          );
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : "Could not reach the backend");
      } finally {
        if (!cancelled) setBooting(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [params]);

  const send = useCallback(
    async (text: string, dsId: string | null) => {
      const question = text.trim();
      if (!question || busy) return;
      setBusy(true);
      setError(null);
      setInput("");
      const assistantId = uid();
      setItems((prev) => [
        ...prev,
        { id: uid(), role: "user", content: question, trace: [] },
        { id: assistantId, role: "assistant", content: "", trace: [], pending: true },
      ]);

      const update = (fn: (item: ChatItem) => ChatItem) =>
        setItems((prev) => prev.map((it) => (it.id === assistantId ? fn(it) : it)));

      const controller = new AbortController();
      abortRef.current = controller;
      try {
        await streamAgent(
          { request: question, dataset_id: dsId, conversation_id: conversationId },
          (event: StreamEvent) => {
            if (event.type === "conversation") setConversationId(event.conversation_id);
            if (event.type === "saved") setConversationId(event.conversation_id);
            if (event.type === "node") {
              const e = event as Extract<StreamEvent, { type: "node" }>;
              update((it) => ({
                ...it,
                trace: [
                  ...it.trace,
                  {
                    ts: new Date().toISOString(),
                    node: e.node,
                    tool: e.tool ?? "",
                    status: e.status ?? "ok",
                    duration_ms: e.duration_ms ?? 0,
                    summary: e.summary ?? "",
                    reason: e.reason ?? "",
                    round: 1,
                  },
                ],
              }));
            }
            if (event.type === "result") {
              const r = event as unknown as AgentResult & { type: string };
              update((it) => ({ ...it, result: r, content: r.answer, pending: false }));
            }
            if (event.type === "error") {
              update((it) => ({ ...it, pending: false, error: event.error }));
            }
          },
          controller.signal,
        );
      } catch (e) {
        const message = e instanceof Error ? e.message : "The analysis failed";
        setError(message);
        update((it) => ({ ...it, pending: false, error: message, content: it.content || "The analysis could not be completed." }));
      } finally {
        setBusy(false);
        abortRef.current = null;
        update((it) => ({ ...it, pending: false }));
      }
    },
    [busy, conversationId],
  );

  useEffect(() => {
    const q = params.get("q");
    if (q && !booting && !startedRef.current) {
      startedRef.current = true;
      send(q, datasetId);
    }
  }, [params, booting, datasetId, send]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [items]);

  const activeDataset = datasets.find((d) => d.id === datasetId) ?? null;
  const suggestions = items.length ? items[items.length - 1]?.result?.followups ?? [] : STARTERS;

  return (
    <div className="flex h-[calc(100vh-7.5rem)] flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="label">AI Analyst</p>
          <h1 className="mt-1 font-display text-2xl font-bold tracking-tight text-slate-100">Ask your data anything</h1>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={datasetId ?? ""}
            onChange={(e) => {
              const id = e.target.value;
              setDatasetId(id);
              const ds = datasets.find((d) => d.id === id);
              if (ds) setActiveDataset({ id: ds.id, name: ds.name, rows: ds.rows, is_demo: ds.is_demo });
            }}
            className="rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2 text-xs text-slate-200 focus:border-indigo-400/60 focus:outline-none"
          >
            <option value="">No dataset</option>
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} · {d.rows.toLocaleString()} rows
              </option>
            ))}
          </select>
          <Badge tone={provider?.mode === "llm" ? "mint" : "slate"}>{provider?.mode === "llm" ? `${provider.active_provider} · ${provider.model}` : "local planner"}</Badge>
        </div>
      </div>

      {error ? (
        <div className="flex items-start gap-2 rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      <div className="glass flex-1 overflow-y-auto p-4 sm:p-6">
        {!booting && !datasets.length ? (
          <EmptyState
            icon={<Database className="h-5 w-5" />}
            title="No dataset yet"
            body="Upload a CSV, Excel or JSON file, or load the synthetic demo dataset to explore the agent end to end."
            action={
              <a href="/app/datasets" className="btn-primary mt-2">
                <Database className="h-4 w-4" /> Add a dataset
              </a>
            }
          />
        ) : items.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center gap-4 text-center">
            <span className="rounded-2xl border border-indigo-400/25 bg-indigo-500/10 p-3">
              <Sparkles className="h-5 w-5 text-indigo-300" />
            </span>
            <div>
              <h2 className="font-display text-xl font-semibold text-slate-100">The agent is ready</h2>
              <p className="mx-auto mt-1 max-w-md text-sm text-slate-400">
                {activeDataset ? `Working on ${activeDataset.name} (${activeDataset.rows.toLocaleString()} rows).` : "Attach a dataset from the selector above."} Ask a
                question and the LangGraph workflow will plan, call real tools and show its trace.
              </p>
            </div>
            <div className="flex max-w-2xl flex-wrap justify-center gap-2">
              {STARTERS.map((s) => (
                <button key={s} onClick={() => send(s, datasetId)} className="chip hover:border-indigo-400/40 hover:text-indigo-200">
                  <Wand2 className="h-3 w-3" /> {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="space-y-6">
            {items.map((item) =>
              item.role === "user" ? (
                <div key={item.id} className="flex justify-end">
                  <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-gradient-to-br from-indigo-500/90 to-violet-500/80 px-4 py-2.5 text-sm text-white shadow-lg shadow-indigo-900/30">
                    {item.content}
                  </div>
                </div>
              ) : (
                <div key={item.id} className="flex gap-3">
                  <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-indigo-400/25 bg-indigo-500/10">
                    <Sparkles className="h-4 w-4 text-indigo-300" />
                  </span>
                  <div className="min-w-0 flex-1">
                    {item.content ? (
                      <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">{item.content}</div>
                    ) : item.pending ? (
                      <div className="flex items-center gap-2 text-sm text-slate-400">
                        <Loader2 className="h-4 w-4 animate-spin text-indigo-300" /> Planning and running tools…
                      </div>
                    ) : null}
                    <WorkflowTimeline events={item.trace} live={item.pending} />
                    {item.result ? (
                      <>
                        <Charts result={item.result} />
                        <Findings result={item.result} />
                        <ToolChips result={item.result} />
                        <Limitations result={item.result} />
                        <RunFooter result={item.result} />
                      </>
                    ) : null}
                    {item.error ? <p className="mt-2 text-xs text-rose-300">{item.error}</p> : null}
                  </div>
                </div>
              ),
            )}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      <div className="glass p-3">
        <div className="flex items-end gap-2">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input, datasetId);
              }
            }}
            rows={1}
            placeholder={datasetId ? "Ask a follow-up, e.g. why did Q4 drop?" : "Attach a dataset to start"}
            className="max-h-32 min-h-[44px] flex-1 resize-none rounded-xl bg-transparent px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none"
          />
          {busy ? (
            <button onClick={() => abortRef.current?.abort()} className="btn-ghost" title="Stop">
              <Square className="h-4 w-4" />
            </button>
          ) : (
            <button onClick={() => send(input, datasetId)} disabled={!input.trim()} className="btn-primary" title="Send">
              <ArrowUp className="h-4 w-4" />
            </button>
          )}
        </div>
        {suggestions.length && items.length ? (
          <div className="mt-2 flex flex-wrap gap-1.5 border-t border-white/5 pt-2">
            {suggestions.slice(0, 4).map((s) => (
              <button key={s} onClick={() => send(s, datasetId)} className="chip hover:border-indigo-400/40 hover:text-indigo-200">
                {s}
              </button>
            ))}
          </div>
        ) : null}
      </div>
    </div>
  );
}

export default function AnalystPage() {
  return (
    <Suspense fallback={<div className="glass h-64 skeleton" />}>
      <AnalystInner />
    </Suspense>
  );
}
