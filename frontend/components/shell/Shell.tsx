"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BarChart3,
  Database,
  FileText,
  History,
  LayoutDashboard,
  LineChart,
  Menu,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { getActiveDataset, onDatasetChange, type ActiveDataset } from "@/lib/active";
import type { ProviderStatus } from "@/lib/types";

const NAV = [
  { href: "/app", label: "Overview", icon: LayoutDashboard },
  { href: "/app/analyst", label: "AI Analyst", icon: Sparkles },
  { href: "/app/datasets", label: "My Datasets", icon: Database },
  { href: "/app/history", label: "Analysis History", icon: History },
  { href: "/app/reports", label: "Reports", icon: FileText },
  { href: "/app/settings", label: "Settings", icon: Settings },
];

export default function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [dataset, setDataset] = useState<ActiveDataset | null>(null);
  const [provider, setProvider] = useState<ProviderStatus | null>(null);

  useEffect(() => {
    setDataset(getActiveDataset());
    const off = onDatasetChange(setDataset);
    api
      .config()
      .then((c) => setProvider(c.provider))
      .catch(() => undefined);
    return off;
  }, []);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  const sidebar = (
    <div className="flex h-full flex-col gap-6 p-5">
      <Link href="/" className="flex items-center gap-2.5">
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 via-violet-500 to-teal-400 shadow-lg shadow-indigo-900/40">
          <LineChart className="h-5 w-5 text-white" />
        </span>
        <span className="font-display text-base font-bold tracking-tight text-slate-100">DataMind AI</span>
      </Link>

      <nav className="flex flex-col gap-1">
        {NAV.map((item) => {
          const active = item.href === "/app" ? pathname === "/app" : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                active
                  ? "bg-gradient-to-r from-indigo-500/20 to-violet-500/10 text-slate-100 ring-1 ring-inset ring-indigo-400/25"
                  : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-200"
              }`}
            >
              <item.icon className={`h-4 w-4 ${active ? "text-indigo-300" : "text-slate-500 group-hover:text-slate-300"}`} />
              {item.label}
              {active ? <span className="ml-auto h-1.5 w-1.5 rounded-full bg-teal-400" /> : null}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto space-y-3">
        <div className="rounded-xl border border-white/8 bg-white/[0.03] p-3">
          <p className="label">Active dataset</p>
          {dataset ? (
            <>
              <p className="mt-1 truncate text-sm font-medium text-slate-200">{dataset.name}</p>
              <p className="text-xs text-slate-500">{dataset.rows.toLocaleString()} rows{dataset.is_demo ? " · demo" : ""}</p>
            </>
          ) : (
            <Link href="/app/datasets" className="mt-1 block text-xs text-indigo-300 hover:text-indigo-200">
              Upload or load the demo →
            </Link>
          )}
        </div>
        <div className="flex items-center gap-2 rounded-xl border border-white/8 bg-white/[0.03] p-3">
          <span className={`h-2 w-2 rounded-full ${provider?.mode === "llm" ? "bg-teal-400" : "bg-amber-400"} ${provider ? "animate-pulseSoft" : ""}`} />
          <div className="min-w-0">
            <p className="truncate text-xs font-medium text-slate-300">
              {provider ? (provider.mode === "llm" ? `AI online · ${provider.active_provider}` : "Local planner mode") : "Checking AI…"}
            </p>
            <p className="truncate text-[10px] text-slate-500">{provider?.model ?? "—"}</p>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-white/[0.06] bg-slate-950/60 backdrop-blur-xl lg:block">
        {sidebar}
      </aside>

      {open ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-950/70 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 border-r border-white/10 bg-slate-950/95">
            <button onClick={() => setOpen(false)} className="absolute right-3 top-4 rounded-lg p-1.5 text-slate-400 hover:bg-white/5">
              <X className="h-4 w-4" />
            </button>
            {sidebar}
          </aside>
        </div>
      ) : null}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 border-b border-white/[0.06] bg-slate-950/70 backdrop-blur-xl">
          <div className="flex h-16 items-center gap-3 px-4 sm:px-6">
            <button onClick={() => setOpen(true)} className="rounded-lg border border-white/10 p-2 text-slate-300 lg:hidden">
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex items-center gap-2 text-sm text-slate-400">
              <BarChart3 className="h-4 w-4 text-indigo-300" />
              <span className="hidden sm:inline">Project</span>
              <span className="font-medium text-slate-200">{dataset?.name ?? "No dataset yet"}</span>
            </div>
            <div className="ml-auto flex items-center gap-3">
              <span className="hidden items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] text-slate-400 sm:inline-flex">
                <span className={`h-1.5 w-1.5 rounded-full ${provider?.mode === "llm" ? "bg-teal-400" : "bg-amber-400"}`} />
                {provider?.mode === "llm" ? `${provider.active_provider} · ${provider.model}` : "local deterministic"}
              </span>
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-xs font-bold text-white">RA</div>
            </div>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}
