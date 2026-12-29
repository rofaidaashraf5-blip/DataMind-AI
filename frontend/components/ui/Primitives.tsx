"use client";

import { motion } from "framer-motion";
import type { ReactNode } from "react";

export function FadeIn({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  return (
    <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.55, delay, ease: [0.16, 1, 0.3, 1] }} className={className}>
      {children}
    </motion.div>
  );
}

export function Stat({ label, value, hint, accent = "text-slate-100" }: { label: string; value: string; hint?: string; accent?: string }) {
  return (
    <div className="glass card-hover p-5">
      <p className="label">{label}</p>
      <p className={`mt-2 font-display text-2xl font-semibold tracking-tight ${accent}`}>{value}</p>
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  );
}

export function Badge({ children, tone = "brand" }: { children: ReactNode; tone?: "brand" | "mint" | "coral" | "slate" | "violet" }) {
  const tones: Record<string, string> = {
    brand: "border-indigo-400/30 bg-indigo-500/15 text-indigo-200",
    violet: "border-violet-400/30 bg-violet-500/15 text-violet-200",
    mint: "border-teal-400/30 bg-teal-500/15 text-teal-200",
    coral: "border-rose-400/30 bg-rose-500/15 text-rose-200",
    slate: "border-white/10 bg-white/5 text-slate-300",
  };
  return <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${tones[tone]}`}>{children}</span>;
}

export function Spinner({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/20 border-t-indigo-300 ${className}`} aria-hidden />
  );
}

export function EmptyState({ icon, title, body, action }: { icon?: ReactNode; title: string; body: string; action?: ReactNode }) {
  return (
    <div className="glass flex flex-col items-center justify-center gap-3 px-6 py-14 text-center">
      {icon ? <div className="rounded-2xl border border-white/10 bg-white/5 p-3 text-indigo-300">{icon}</div> : null}
      <h3 className="font-display text-lg font-semibold text-slate-100">{title}</h3>
      <p className="max-w-md text-sm leading-relaxed text-slate-400">{body}</p>
      {action}
    </div>
  );
}
