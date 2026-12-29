"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight, Database, FileText, Sparkles, Timer, TrendingUp } from "lucide-react";
import { api } from "@/lib/api";
import { getActiveDataset, onDatasetChange, type ActiveDataset } from "@/lib/active";
import type { Conversation, Dataset, Profile, ProviderStatus, ReportItem } from "@/lib/types";
import { Badge, Stat } from "@/components/ui/Primitives";

export default function OverviewPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [active, setActive] = useState<ActiveDataset | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [provider, setProvider] = useState<ProviderStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [ds, convs, reps, cfg] = await Promise.all([api.listDatasets(), api.conversations(), api.reports(), api.config()]);
        if (cancelled) return;
        setDatasets(ds.datasets);
        setConversations(convs.conversations);
        setReports(reps.reports);
        setProvider(cfg.provider);
        const stored = getActiveDataset();
        const chosen = stored && ds.datasets.some((d) => d.id === stored.id) ? stored : ds.datasets[0] ?? null;
        setActive(chosen);
        if (chosen) {
          const detail = await api.getDataset(chosen.id);
          if (!cancelled) setProfile(detail.profile);
        }
      } catch {
        /* backend offline: the page still renders its empty states */
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    const off = onDatasetChange((ds) => {
      setActive(ds);
      if (ds) api.getDataset(ds.id).then((d) => setProfile(d.profile)).catch(() => setProfile(null));
    });
    return () => {
      cancelled = true;
      off();
    };
  }, []);

  const lastConversation = conversations[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="label">Overview</p>
          <h1 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-100">Welcome back, Rofaida</h1>
          <p className="mt-1 text-sm text-slate-400">
            {active ? (
              <>
                Working on <span className="text-slate-200">{active.name}</span>
              </>
            ) : (
              "Start by uploading a dataset or loading the demo."
            )}
          </p>
        </div>
        <div className="flex gap-2">
          <Link href="/app/datasets" className="btn-ghost">
            <Database className="h-4 w-4" /> Datasets
          </Link>
          <Link href="/app/analyst" className="btn-primary">
            <Sparkles className="h-4 w-4" /> Ask the analyst
          </Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Datasets" value={loading ? "—" : String(datasets.length)} hint={active ? active.name : "None active"} />
        <Stat
          label="Rows in scope"
          value={loading ? "—" : (profile?.rows ?? active?.rows ?? 0).toLocaleString()}
          hint={profile ? `${profile.columns} columns · ${profile.duplicate_rows} duplicates` : "Upload to see the profile"}
        />
        <Stat
          label="Data quality"
          value={profile ? `${profile.quality.score}/100` : "—"}
          hint={profile ? `${profile.missing_pct}% missing cells` : "Computed on upload"}
          accent="text-teal-200"
        />
        <Stat label="Analyses run" value={loading ? "—" : String(conversations.length)} hint={`${reports.length} report(s) generated`} accent="text-violet-200" />
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.35fr_0.65fr]">
        <div className="glass p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="label">Engine</p>
              <h2 className="mt-1 font-display text-lg font-semibold text-slate-100">
                {provider?.mode === "llm" ? `${provider.active_provider} · ${provider.model}` : "Local deterministic planner"}
              </h2>
            </div>
            <Badge tone={provider?.mode === "llm" ? "mint" : "slate"}>{provider?.mode === "llm" ? "LLM reasoning" : "no API key"}</Badge>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-slate-400">{provider?.message ?? "Checking the configured provider…"}</p>
          <div className="mt-5 grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
              <p className="text-xs text-slate-500">Workflow</p>
              <p className="mt-1 text-sm text-slate-200">LangGraph StateGraph</p>
            </div>
            <div className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
              <p className="text-xs text-slate-500">Tools registered</p>
              <p className="mt-1 text-sm text-slate-200">11 schema-validated</p>
            </div>
            <div className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
              <p className="text-xs text-slate-500">Review</p>
              <p className="mt-1 text-sm text-slate-200">Critic pass on every run</p>
            </div>
          </div>
        </div>

        <div className="glass p-6">
          <p className="label">Recent activity</p>
          <div className="mt-3 space-y-3">
            {conversations.slice(0, 4).map((c) => (
              <Link key={c.id} href={`/app/analyst?conversation=${c.id}`} className="flex items-start gap-2 rounded-lg p-2 hover:bg-white/[0.04]">
                <Timer className="mt-0.5 h-3.5 w-3.5 text-indigo-300" />
                <div className="min-w-0">
                  <p className="truncate text-sm text-slate-200">{c.title}</p>
                  <p className="text-[11px] text-slate-500">{new Date(c.created_at).toLocaleString()}</p>
                </div>
              </Link>
            ))}
            {!conversations.length ? <p className="text-sm text-slate-500">No analyses yet. Ask your first question.</p> : null}
          </div>
        </div>
      </div>

      {profile ? (
        <div className="glass p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="label">Dataset profile</p>
              <h2 className="mt-1 font-display text-lg font-semibold text-slate-100">{active?.name}</h2>
            </div>
            <Link href={`/app/datasets/detail?id=${active?.id}`} className="text-xs text-indigo-300 hover:text-indigo-200">
              Open dataset workspace <ArrowUpRight className="inline h-3 w-3" />
            </Link>
          </div>
          <div className="mt-4 grid gap-3 md:grid-cols-3">
            {profile.column_profiles.slice(0, 6).map((c) => (
              <div key={c.name} className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
                <div className="flex items-center justify-between">
                  <p className="truncate text-sm font-medium text-slate-200">{c.name}</p>
                  <span className="text-[10px] uppercase tracking-wide text-slate-500">{c.kind}</span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {c.missing_pct}% missing · {c.unique.toLocaleString()} unique
                </p>
                {c.stats ? (
                  <p className="mt-1 text-xs text-slate-400">
                    mean {c.stats.mean.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                  </p>
                ) : null}
              </div>
            ))}
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {profile.quality.issues.slice(0, 4).map((i, idx) => (
              <span key={idx} className="chip">
                <TrendingUp className="h-3 w-3 text-amber-300" /> {i.message}
              </span>
            ))}
          </div>
        </div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2">
        <Link href="/app/reports" className="glass card-hover flex items-center justify-between p-5">
          <div>
            <p className="label">Reports</p>
            <p className="mt-1 text-sm text-slate-300">{reports.length ? `${reports.length} ready to download` : "Generate one from any analysis"}</p>
          </div>
          <FileText className="h-5 w-5 text-teal-300" />
        </Link>
        <Link href={lastConversation ? `/app/analyst?conversation=${lastConversation.id}` : "/app/analyst"} className="glass card-hover flex items-center justify-between p-5">
          <div>
            <p className="label">Continue</p>
            <p className="mt-1 truncate text-sm text-slate-300">{lastConversation ? lastConversation.title : "Start a new analysis"}</p>
          </div>
          <Sparkles className="h-5 w-5 text-indigo-300" />
        </Link>
      </div>
    </div>
  );
}
