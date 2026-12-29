"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, Brain, ChevronDown, CircleCheck, Database, FileText, ScanSearch, ShieldCheck, Sparkles, Wand2 } from "lucide-react";
import type { TraceEvent } from "@/lib/types";

const NODE_META: Record<string, { label: string; icon: typeof Brain }> = {
  supervisor: { label: "Planning", icon: Brain },
  data_understanding: { label: "Understanding the dataset", icon: Database },
  analysis: { label: "Running analysis", icon: ScanSearch },
  visualization: { label: "Building charts", icon: Wand2 },
  retrieval: { label: "Retrieving documentation", icon: FileText },
  report: { label: "Compiling report", icon: FileText },
  insight: { label: "Writing insights", icon: Sparkles },
  critic: { label: "Reviewing findings", icon: ShieldCheck },
  respond: { label: "Answering", icon: CircleCheck },
};

export function WorkflowTimeline({ events, live }: { events: TraceEvent[]; live?: boolean }) {
  const [open, setOpen] = useState(false);
  if (!events.length) return null;
  const visible = events.filter((e) => e.node !== "respond");

  return (
    <div className="mt-3 rounded-xl border border-white/8 bg-slate-950/40 p-3">
      <button onClick={() => setOpen((v) => !v)} className="flex w-full items-center gap-2 text-left">
        <span className={`h-1.5 w-1.5 rounded-full ${live ? "animate-pulse bg-teal-400" : "bg-teal-400"}`} />
        <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">
          {live ? "Agent working" : `Workflow · ${visible.length} steps`}
        </span>
        <ChevronDown className={`ml-auto h-3.5 w-3.5 text-slate-500 transition ${open ? "rotate-180" : ""}`} />
      </button>
      <div className="mt-2 space-y-1.5">
        <AnimatePresence initial={false}>
          {(open ? visible : visible.slice(-1)).map((e, i) => {
            const meta = NODE_META[e.node] ?? { label: e.node, icon: Brain };
            const ok = e.status === "ok";
            return (
              <motion.div key={`${e.ts}-${i}`} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} className="flex items-start gap-2">
                <meta.icon className={`mt-0.5 h-3.5 w-3.5 ${ok ? "text-indigo-300" : "text-amber-300"}`} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                    <span className="text-xs font-medium text-slate-200">{meta.label}</span>
                    {e.tool && e.tool !== "plan" && e.tool !== "final_answer" ? (
                      <code className="rounded bg-indigo-500/10 px-1.5 py-0.5 text-[10px] text-indigo-200">{e.tool}</code>
                    ) : null}
                    {e.duration_ms ? <span className="text-[10px] text-slate-600">{Math.round(e.duration_ms)}ms</span> : null}
                    {!ok ? <AlertTriangle className="h-3 w-3 text-amber-400" /> : null}
                  </div>
                  {e.reason ? <p className="truncate text-[11px] text-slate-500">{e.reason}</p> : null}
                  {open && e.summary ? <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500">{e.summary}</p> : null}
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </div>
  );
}
