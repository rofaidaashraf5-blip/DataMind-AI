"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AlertTriangle, ArrowLeft, CheckCircle2, Columns3, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { setActiveDataset } from "@/lib/active";
import type { Dataset, Profile } from "@/lib/types";
import { Badge, Stat } from "@/components/ui/Primitives";

function DatasetDetailInner() {
  const search = useSearchParams();
  const id = search.get("id") ?? "";
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [preview, setPreview] = useState<{ columns: string[]; rows: Record<string, unknown>[]; total_rows: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const res = await api.getDataset(id);
        setDataset(res.dataset);
        setProfile(res.profile);
        setActiveDataset({ id: res.dataset.id, name: res.dataset.name, rows: res.dataset.rows, is_demo: res.dataset.is_demo });
        const p = await api.preview(id, 20);
        setPreview(p);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Could not load the dataset");
      }
    })();
  }, [id]);

  if (error) return <p className="rounded-xl border border-rose-400/30 bg-rose-500/10 p-4 text-sm text-rose-200">{error}</p>;
  if (!dataset || !profile) return <div className="glass h-64 skeleton" />;

  return (
    <div className="space-y-6">
      <Link href="/app/datasets" className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-200">
        <ArrowLeft className="h-3.5 w-3.5" /> All datasets
      </Link>

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="label">Dataset workspace</p>
          <h1 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-100">{dataset.name}</h1>
          <p className="mt-1 text-sm text-slate-400">
            {dataset.original_filename} · uploaded {new Date(dataset.created_at).toLocaleString()}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {dataset.is_demo ? <Badge tone="mint">synthetic demo data</Badge> : null}
          <Link href={`/app/analyst?dataset=${dataset.id}`} className="btn-primary">
            <Sparkles className="h-4 w-4" /> Analyze this dataset
          </Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Rows" value={profile.rows.toLocaleString()} />
        <Stat label="Columns" value={String(profile.columns)} hint={`${profile.numeric_columns.length} numeric · ${profile.categorical_columns.length} categorical`} />
        <Stat label="Duplicate rows" value={profile.duplicate_rows.toLocaleString()} hint={`${profile.missing_pct}% missing cells`} />
        <Stat label="Quality score" value={`${profile.quality.score}/100`} hint={`${profile.quality.completeness_pct}% complete`} accent="text-teal-200" />
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.4fr_0.6fr]">
        <div className="glass overflow-hidden">
          <div className="flex items-center justify-between border-b border-white/5 px-5 py-3">
            <p className="text-sm font-medium text-slate-200">Preview</p>
            <span className="text-xs text-slate-500">{preview ? `${preview.rows.length} of ${preview.total_rows.toLocaleString()} rows` : "loading…"}</span>
          </div>
          <div className="max-h-[420px] overflow-auto">
            <table className="w-full border-collapse text-xs">
              <thead className="sticky top-0 bg-slate-950/90 backdrop-blur">
                <tr>
                  {preview?.columns.map((c) => (
                    <th key={c} className="whitespace-nowrap border-b border-white/10 px-3 py-2 text-left font-medium text-slate-400">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview?.rows.map((row, i) => (
                  <tr key={i} className="odd:bg-white/[0.015]">
                    {preview.columns.map((c) => (
                      <td key={c} className="whitespace-nowrap px-3 py-1.5 text-slate-300">
                        {row[c] === null || row[c] === undefined ? <span className="text-slate-600">—</span> : String(row[c])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="glass p-5">
          <p className="label">Data quality</p>
          <div className="mt-3 space-y-2">
            {profile.quality.issues.length ? (
              profile.quality.issues.map((i, idx) => (
                <div key={idx} className="flex items-start gap-2 text-xs text-slate-400">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
                  <span>{i.message}</span>
                </div>
              ))
            ) : (
              <div className="flex items-center gap-2 text-xs text-teal-200">
                <CheckCircle2 className="h-3.5 w-3.5" /> No structural issues detected.
              </div>
            )}
          </div>
          <div className="divider my-4" />
          <p className="label">Detected</p>
          <dl className="mt-2 space-y-1.5 text-xs">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Date column</dt>
              <dd className="text-slate-300">{profile.detected_date_column ?? "none"}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Candidate targets</dt>
              <dd className="truncate text-slate-300">{profile.candidate_targets.join(", ") || "none"}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Memory</dt>
              <dd className="text-slate-300">{profile.memory_kb.toLocaleString()} KB</dd>
            </div>
          </dl>
        </div>
      </div>

      <div className="glass p-5">
        <div className="flex items-center gap-2">
          <Columns3 className="h-4 w-4 text-indigo-300" />
          <p className="text-sm font-medium text-slate-200">Columns</p>
        </div>
        <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {profile.column_profiles.map((c) => (
            <div key={c.name} className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="truncate text-sm font-medium text-slate-200">{c.name}</p>
                <Badge tone={c.kind === "numeric" ? "brand" : c.kind === "datetime" ? "violet" : "slate"}>{c.kind}</Badge>
              </div>
              <div className="mt-2 grid grid-cols-3 gap-1 text-center text-[11px]">
                <div>
                  <p className="text-slate-300">{c.unique.toLocaleString()}</p>
                  <p className="text-slate-600">unique</p>
                </div>
                <div>
                  <p className="text-slate-300">{c.missing_pct}%</p>
                  <p className="text-slate-600">missing</p>
                </div>
                <div>
                  <p className="text-slate-300">{c.outliers_iqr ?? "—"}</p>
                  <p className="text-slate-600">outliers</p>
                </div>
              </div>
              {c.stats ? (
                <p className="mt-2 text-[11px] text-slate-500">
                  {c.stats.min.toLocaleString(undefined, { maximumFractionDigits: 1 })} → {c.stats.max.toLocaleString(undefined, { maximumFractionDigits: 1 })} · mean{" "}
                  {c.stats.mean.toLocaleString(undefined, { maximumFractionDigits: 1 })}
                </p>
              ) : null}
              {c.top_values?.length ? (
                <div className="mt-2 space-y-1">
                  {c.top_values.slice(0, 3).map((v) => (
                    <div key={v.value} className="flex items-center gap-2">
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/5">
                        <div className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-violet-400" style={{ width: `${Math.min(100, (v.count / (c.top_values?.[0]?.count || 1)) * 100)}%` }} />
                      </div>
                      <span className="w-24 truncate text-[10px] text-slate-500">{v.value}</span>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function DatasetDetailPage() {
  return (
    <Suspense fallback={<div className="glass h-64 skeleton" />}>
      <DatasetDetailInner />
    </Suspense>
  );
}
