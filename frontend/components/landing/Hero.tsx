"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { ArrowRight, BrainCircuit, FileUp, Loader2, Sparkles, Wand2 } from "lucide-react";
import { api } from "@/lib/api";
import type { Dataset } from "@/lib/types";

const EXAMPLES = [
  "Analyze business performance and tell me what to fix first",
  "Which products drive the most revenue, and which are falling behind?",
  "Detect unusual orders and explain what is going on",
  "How did revenue trend over the year?",
];

export default function Hero() {
  const router = useRouter();
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState<"upload" | "demo" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api
      .listDatasets()
      .then((r) => setDataset(r.datasets[0] ?? null))
      .catch(() => undefined);
  }, []);

  const goToAnalyst = useCallback(
    (datasetId?: string, q?: string) => {
      const params = new URLSearchParams();
      if (datasetId) params.set("dataset", datasetId);
      if (q) params.set("q", q);
      router.push(`/app/analyst${params.toString() ? `?${params}` : ""}`);
    },
    [router],
  );

  const upload = useCallback(
    async (file: File) => {
      setBusy("upload");
      setError(null);
      try {
        const res = await api.uploadDataset(file);
        setDataset(res.dataset);
        goToAnalyst(res.dataset.id, question || undefined);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Upload failed");
      } finally {
        setBusy(null);
      }
    },
    [goToAnalyst, question],
  );

  const loadDemo = useCallback(async () => {
    setBusy("demo");
    setError(null);
    try {
      const res = await api.loadDemo();
      setDataset(res.dataset);
      goToAnalyst(res.dataset.id, question || undefined);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the demo dataset");
    } finally {
      setBusy(null);
    }
  }, [goToAnalyst, question]);

  return (
    <section className="relative overflow-hidden">
      <div className="pointer-events-none absolute inset-0 grid-lines" />
      <div className="pointer-events-none absolute -left-40 top-10 h-80 w-80 rounded-full bg-indigo-600/25 blur-[110px]" />
      <div className="pointer-events-none absolute right-0 top-40 h-72 w-72 rounded-full bg-violet-600/20 blur-[110px]" />

      <div className="relative mx-auto max-w-6xl px-6 pb-10 pt-16 sm:pt-24">
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }} className="flex flex-col items-center text-center">
          <span className="chip">
            <Sparkles className="h-3.5 w-3.5 text-teal-300" />
            LangGraph agent · real tool calls · grounded answers
          </span>
          <h1 className="mt-6 max-w-4xl font-display text-5xl font-extrabold leading-[1.05] tracking-tight sm:text-6xl">
            Turn Your Data <span className="gradient-text">Into Decisions.</span>
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-400 sm:text-lg">
            DataMind AI is an autonomous data analyst. Drop in a dataset, ask a question in plain language, and watch the agent plan its
            work, run real analysis tools, chart what it found and explain what to do next.
          </p>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 22 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65, delay: 0.12 }}
          className="glass-strong relative mx-auto mt-10 max-w-3xl p-2.5"
        >
          <div className="rounded-xl bg-slate-950/50 p-4 sm:p-5">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <BrainCircuit className="h-4 w-4 text-indigo-300" />
              Ask the analyst
            </div>
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  goToAnalyst(dataset?.id, question || undefined);
                }
              }}
              rows={2}
              placeholder="e.g. Which products drive revenue, and where should we act?"
              className="mt-2 w-full resize-none bg-transparent text-[15px] leading-relaxed text-slate-100 placeholder:text-slate-500 focus:outline-none"
            />
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-white/5 pt-3">
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <FileUp className="h-3.5 w-3.5" />
                {dataset ? (
                  <span className="text-slate-400">
                    Active dataset: <span className="text-indigo-300">{dataset.name}</span> · {dataset.rows.toLocaleString()} rows
                  </span>
                ) : (
                  <span>CSV, Excel or JSON · up to 25 MB</span>
                )}
              </div>
              <button onClick={() => goToAnalyst(dataset?.id, question || undefined)} className="btn-primary">
                Analyze <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </motion.div>

        <div className="mx-auto mt-4 flex max-w-3xl flex-wrap items-center justify-center gap-2">
          {EXAMPLES.map((q) => (
            <button key={q} onClick={() => goToAnalyst(dataset?.id, q)} className="chip hover:border-indigo-400/40 hover:text-indigo-200">
              <Wand2 className="h-3 w-3" /> {q}
            </button>
          ))}
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const file = e.dataTransfer.files?.[0];
            if (file) upload(file);
          }}
          onClick={() => inputRef.current?.click()}
          className={`mx-auto mt-8 flex max-w-3xl cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border border-dashed px-6 py-8 text-center transition ${
            dragging ? "border-indigo-400/70 bg-indigo-500/10" : "border-white/12 bg-white/[0.02] hover:border-indigo-400/40 hover:bg-white/[0.04]"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".csv,.xlsx,.xls,.json"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) upload(file);
            }}
          />
          {busy === "upload" ? <Loader2 className="h-5 w-5 animate-spin text-indigo-300" /> : <FileUp className="h-5 w-5 text-indigo-300" />}
          <p className="text-sm font-medium text-slate-200">Drop a dataset here, or click to browse</p>
          <p className="text-xs text-slate-500">The agent profiles it before it analyses anything.</p>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-3 text-sm">
          <button onClick={loadDemo} disabled={busy !== null} className="btn-ghost">
            {busy === "demo" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4 text-teal-300" />}
            Explore the demo dataset
          </button>
          <span className="text-xs text-slate-500">3,183 synthetic sales rows, clearly labelled as demo data.</span>
        </div>
        {error ? <p className="mt-4 text-center text-sm text-rose-300">{error}</p> : null}
      </div>
    </section>
  );
}
