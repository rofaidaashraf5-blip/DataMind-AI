"use client";

import { AlertTriangle, Download, Lightbulb, LineChart as LineChartIcon, ListChecks, ShieldCheck } from "lucide-react";
import ChartView from "./ChartView";
import type { AgentResult, Finding } from "@/lib/types";

export function ToolChips({ result }: { result: AgentResult }) {
  if (!result.tool_calls?.length) return null;
  return (
    <div className="mt-3 flex flex-wrap gap-1.5">
      {result.tool_calls.map((t, i) => (
        <span
          key={`${t.tool}-${i}`}
          title={t.summary || t.error || ""}
          className={`inline-flex items-center gap-1.5 rounded-lg border px-2 py-1 text-[11px] ${
            t.status === "ok" ? "border-teal-400/25 bg-teal-500/10 text-teal-200" : "border-rose-400/30 bg-rose-500/10 text-rose-200"
          }`}
        >
          <code>{t.tool}</code>
          <span className="text-slate-500">{t.duration_ms ? `${Math.round(t.duration_ms)}ms` : ""}</span>
        </span>
      ))}
    </div>
  );
}

export function Findings({ result }: { result: AgentResult }) {
  const findings: Finding[] = (result.findings || []).filter((f) => f.kind !== "summary");
  const recommendations = findings.filter((f) => f.kind === "recommendation");
  const observed = findings.filter((f) => f.kind !== "recommendation").slice(0, 6);
  if (!findings.length) return null;
  return (
    <div className="mt-4 grid gap-3 md:grid-cols-2">
      <div className="space-y-2">
        <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
          <ListChecks className="h-3.5 w-3.5" /> Findings from the data
        </p>
        {observed.map((f, i) => (
          <div key={i} className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
            <p className="text-sm font-medium text-slate-200">{f.title}</p>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">{f.detail}</p>
            {f.evidence_tool ? <code className="mt-1.5 inline-block rounded bg-indigo-500/10 px-1.5 py-0.5 text-[10px] text-indigo-200">{f.evidence_tool}</code> : null}
          </div>
        ))}
      </div>
      {recommendations.length ? (
        <div className="space-y-2">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
            <Lightbulb className="h-3.5 w-3.5" /> Recommendations
          </p>
          {recommendations.map((f, i) => (
            <div key={i} className="rounded-xl border border-amber-400/20 bg-amber-500/[0.07] p-3">
              <p className="text-sm font-medium text-amber-100">{f.title}</p>
              <p className="mt-1 text-xs leading-relaxed text-amber-200/70">{f.detail}</p>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}

export function Charts({ result }: { result: AgentResult }) {
  if (!result.charts?.length) return null;
  return (
    <div className="mt-4 space-y-4">
      {result.charts.map((c) => (
        <figure key={c.id} className="rounded-xl border border-white/8 bg-slate-950/50 p-3">
          <div className="mb-1 flex items-center gap-2">
            <LineChartIcon className="h-3.5 w-3.5 text-violet-300" />
            <figcaption className="text-xs font-medium text-slate-300">{c.title}</figcaption>
          </div>
          <ChartView figure={c.figure} height={300} />
          <p className="mt-1 text-[11px] leading-relaxed text-slate-500">{c.explanation}</p>
        </figure>
      ))}
    </div>
  );
}

export function RunFooter({ result }: { result: AgentResult }) {
  return (
    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-white/5 pt-3 text-[11px] text-slate-500">
      <span className="inline-flex items-center gap-1">
        <ShieldCheck className={`h-3.5 w-3.5 ${result.critique?.supported === false ? "text-amber-400" : "text-teal-300"}`} />
        {result.critique?.supported === false ? `${result.critique.issues?.length ?? 0} claim(s) flagged by the critic` : "All findings verified against tool output"}
      </span>
      <span>·</span>
      <span>{result.provider_mode === "llm" ? `${result.provider} reasoning` : "local deterministic planner"}</span>
      <span>·</span>
      <span>{result.duration_ms ? `${(result.duration_ms / 1000).toFixed(2)}s` : ""}</span>
      <span>·</span>
      <span>{result.tool_calls?.length ?? 0} tool calls</span>
    </div>
  );
}

export function Limitations({ result }: { result: AgentResult }) {
  const items = (result.limitations || []).filter(Boolean);
  if (!items.length) return null;
  return (
    <details className="mt-3 rounded-xl border border-white/8 bg-white/[0.02] p-3">
      <summary className="flex cursor-pointer items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
        <AlertTriangle className="h-3.5 w-3.5" /> Limitations & notes ({items.length})
      </summary>
      <ul className="mt-2 space-y-1 text-xs text-slate-400">
        {items.map((l, i) => (
          <li key={i}>· {l}</li>
        ))}
      </ul>
    </details>
  );
}

export function ReportLinks({ conversationId }: { conversationId: string }) {
  return (
    <a href={`/app/reports?conversation=${conversationId}`} className="btn-ghost mt-3 text-xs">
      <Download className="h-3.5 w-3.5" /> Open reports
    </a>
  );
}
