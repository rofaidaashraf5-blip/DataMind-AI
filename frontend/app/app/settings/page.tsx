"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, KeyRound, Server, ShieldCheck, Wrench } from "lucide-react";
import { api } from "@/lib/api";
import type { AppConfig } from "@/lib/types";
import { Badge } from "@/components/ui/Primitives";

export default function SettingsPage() {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .config()
      .then(setConfig)
      .catch((e) => setError(e instanceof Error ? e.message : "Could not load configuration"));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <p className="label">Settings</p>
        <h1 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-100">Engine & environment</h1>
        <p className="mt-1 text-sm text-slate-400">Provider configuration is read from environment variables on the backend. Keys never reach the browser.</p>
      </div>

      {error ? <p className="rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-200">{error}</p> : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="glass p-6">
          <div className="flex items-center justify-between">
            <p className="flex items-center gap-2 text-sm font-medium text-slate-200">
              <Server className="h-4 w-4 text-indigo-300" /> Reasoning provider
            </p>
            <Badge tone={config?.provider.mode === "llm" ? "mint" : "slate"}>{config?.provider.mode === "llm" ? "connected" : "not configured"}</Badge>
          </div>
          <dl className="mt-4 space-y-2 text-sm">
            <div className="flex justify-between gap-3">
              <dt className="text-slate-500">Configured</dt>
              <dd className="text-slate-200">{config?.provider.configured_provider ?? "—"}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-500">Active</dt>
              <dd className="text-slate-200">{config?.provider.active_provider ?? "—"}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-500">Model</dt>
              <dd className="text-slate-200">{config?.provider.model ?? "—"}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-500">API key present</dt>
              <dd className="text-slate-200">{config?.provider.api_key_present ? "yes" : "no"}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-500">Embeddings</dt>
              <dd className="text-slate-200">{config?.embeddings ?? "—"}</dd>
            </div>
          </dl>
          <p className="mt-4 rounded-xl border border-white/8 bg-white/[0.03] p-3 text-xs leading-relaxed text-slate-400">{config?.provider.message}</p>
        </div>

        <div className="glass p-6">
          <p className="flex items-center gap-2 text-sm font-medium text-slate-200">
            <KeyRound className="h-4 w-4 text-teal-300" /> Add a free Gemini key
          </p>
          <ol className="mt-3 space-y-2 text-sm text-slate-400">
            <li>1. Open aistudio.google.com and sign in with your Google account.</li>
            <li>2. Create an API key (free tier, no card required).</li>
            <li>
              3. In the backend <code className="rounded bg-indigo-500/10 px-1.5 py-0.5 text-[11px] text-indigo-200">.env</code>, set{" "}
              <code className="rounded bg-indigo-500/10 px-1.5 py-0.5 text-[11px] text-indigo-200">LLM_PROVIDER=gemini</code> and{" "}
              <code className="rounded bg-indigo-500/10 px-1.5 py-0.5 text-[11px] text-indigo-200">GEMINI_API_KEY=...</code>
            </li>
            <li>4. Restart the backend. This page will show “connected”.</li>
          </ol>
          <p className="mt-3 text-xs text-slate-500">
            Without a key the agent still runs: the local deterministic planner drives the same LangGraph workflow and the same real tools.
          </p>
        </div>
      </div>

      <div className="glass p-6">
        <p className="flex items-center gap-2 text-sm font-medium text-slate-200">
          <Wrench className="h-4 w-4 text-violet-300" /> Registered tools ({config?.tools.length ?? 0})
        </p>
        <div className="mt-4 grid gap-2 md:grid-cols-2">
          {config?.tools.map((t) => (
            <div key={t.name} className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
              <div className="flex items-center justify-between gap-2">
                <code className="text-xs text-indigo-200">{t.name}</code>
                <span className="text-[10px] uppercase tracking-wide text-slate-600">{t.category}</span>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">{t.description}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="glass p-6">
        <p className="flex items-center gap-2 text-sm font-medium text-slate-200">
          <ShieldCheck className="h-4 w-4 text-teal-300" /> Limits & safeguards
        </p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Max upload", value: `${config?.limits.max_upload_mb ?? "—"} MB` },
            { label: "Max rows", value: (config?.limits.max_rows ?? 0).toLocaleString() },
            { label: "Sandbox timeout", value: `${config?.limits.python_timeout_seconds ?? "—"} s` },
            { label: "Allowed files", value: config?.limits.allowed_extensions.join(" ") ?? "—" },
          ].map((l) => (
            <div key={l.label} className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
              <p className="text-[10px] uppercase tracking-wide text-slate-500">{l.label}</p>
              <p className="mt-1 text-sm text-slate-200">{l.value}</p>
            </div>
          ))}
        </div>
        <ul className="mt-4 space-y-1.5 text-xs text-slate-400">
          <li className="flex items-center gap-2">
            <CheckCircle2 className="h-3.5 w-3.5 text-teal-300" /> Python analysis runs in a separate process with CPU/memory limits and blocked OS/network imports.
          </li>
          <li className="flex items-center gap-2">
            <CheckCircle2 className="h-3.5 w-3.5 text-teal-300" /> SQL is SELECT-only; write and DDL keywords are rejected before execution.
          </li>
          <li className="flex items-center gap-2">
            <CheckCircle2 className="h-3.5 w-3.5 text-teal-300" /> Retrieved documentation is passed to the model as context, never merged with dataset numbers.
          </li>
          <li className="flex items-center gap-2">
            <CheckCircle2 className="h-3.5 w-3.5 text-teal-300" /> Every session sees only its own datasets, conversations and reports.
          </li>
        </ul>
      </div>
    </div>
  );
}
