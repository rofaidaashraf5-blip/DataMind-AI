"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Database, FileUp, Loader2, Sparkles, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { setActiveDataset } from "@/lib/active";
import type { Dataset } from "@/lib/types";
import { Badge, EmptyState } from "@/components/ui/Primitives";

export default function DatasetsPage() {
  const router = useRouter();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [busy, setBusy] = useState<"upload" | "demo" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const fileRef = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async () => {
    try {
      const res = await api.listDatasets();
      setDatasets(res.datasets);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load datasets");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const upload = async (file: File) => {
    setBusy("upload");
    setError(null);
    try {
      const res = await api.uploadDataset(file);
      setActiveDataset({ id: res.dataset.id, name: res.dataset.name, rows: res.dataset.rows, is_demo: res.dataset.is_demo });
      router.push(`/app/datasets/detail?id=${res.dataset.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setBusy(null);
    }
  };

  const loadDemo = async () => {
    setBusy("demo");
    setError(null);
    try {
      const res = await api.loadDemo();
      setActiveDataset({ id: res.dataset.id, name: res.dataset.name, rows: res.dataset.rows, is_demo: true });
      router.push(`/app/datasets/detail?id=${res.dataset.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the demo dataset");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="label">My Datasets</p>
          <h1 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-100">Dataset workspace</h1>
          <p className="mt-1 text-sm text-slate-400">Every upload is profiled before the agent can analyse it.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={loadDemo} disabled={busy !== null} className="btn-ghost">
            {busy === "demo" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4 text-teal-300" />} Demo data
          </button>
          <button onClick={() => fileRef.current?.click()} disabled={busy !== null} className="btn-primary">
            {busy === "upload" ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />} Upload dataset
          </button>
          <input
            ref={fileRef}
            type="file"
            accept=".csv,.xlsx,.xls,.json"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) upload(f);
            }}
          />
        </div>
      </div>

      {error ? <p className="rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-200">{error}</p> : null}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <div key={i} className="glass h-36 skeleton" />
          ))}
        </div>
      ) : datasets.length ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {datasets.map((d) => (
            <div key={d.id} className="glass card-hover p-5">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate font-display text-base font-semibold text-slate-100">{d.name}</p>
                  <p className="truncate text-xs text-slate-500">{d.original_filename}</p>
                </div>
                {d.is_demo ? <Badge tone="mint">demo</Badge> : null}
              </div>
              <div className="mt-4 grid grid-cols-3 gap-2 text-center">
                <div>
                  <p className="text-sm font-semibold text-slate-200">{d.rows.toLocaleString()}</p>
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">rows</p>
                </div>
                <div>
                  <p className="text-sm font-semibold text-slate-200">{d.columns}</p>
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">cols</p>
                </div>
                <div>
                  <p className="text-sm font-semibold text-teal-200">{d.quality_score ?? "—"}</p>
                  <p className="text-[10px] uppercase tracking-wide text-slate-500">quality</p>
                </div>
              </div>
              <div className="mt-4 flex items-center justify-between">
                <Link href={`/app/datasets/detail?id=${d.id}`} className="text-xs text-indigo-300 hover:text-indigo-200">
                  Open workspace →
                </Link>
                <button
                  onClick={async () => {
                    if (!confirm(`Delete ${d.name}?`)) return;
                    await api.deleteDataset(d.id);
                    refresh();
                  }}
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-500/10 hover:text-rose-300"
                  title="Delete dataset"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={<Database className="h-5 w-5" />}
          title="No datasets yet"
          body="Upload a CSV, Excel or JSON file (up to 25 MB), or load the synthetic demo dataset to try the full pipeline."
          action={
            <button onClick={loadDemo} className="btn-primary mt-2">
              <Sparkles className="h-4 w-4" /> Load demo dataset
            </button>
          }
        />
      )}
    </div>
  );
}
