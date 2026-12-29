import Link from "next/link";
import { ArrowRight, Github, LineChart } from "lucide-react";
import Hero from "@/components/landing/Hero";
import FeatureGrid from "@/components/landing/FeatureGrid";
import WorkflowPreview from "@/components/landing/WorkflowPreview";

export default function LandingPage() {
  return (
    <main className="min-h-screen">
      <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <Link href="/" className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 via-violet-500 to-teal-400 shadow-lg shadow-indigo-900/40">
            <LineChart className="h-5 w-5 text-white" />
          </span>
          <span className="font-display text-lg font-bold tracking-tight text-slate-100">DataMind AI</span>
        </Link>
        <nav className="hidden items-center gap-6 text-sm text-slate-400 sm:flex">
          <a href="#features" className="hover:text-slate-200">Features</a>
          <a href="#workflow" className="hover:text-slate-200">How it works</a>
          <Link href="/app" className="hover:text-slate-200">Dashboard</Link>
        </nav>
        <Link href="/app/analyst" className="btn-primary">
          Open the app <ArrowRight className="h-4 w-4" />
        </Link>
      </header>

      <Hero />
      <div id="features">
        <FeatureGrid />
      </div>
      <div id="workflow">
        <WorkflowPreview />
      </div>

      <footer className="border-t border-white/5 py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-6 text-xs text-slate-500 sm:flex-row">
          <p>DataMind AI — autonomous data analyst. Built with LangGraph, FastAPI, Next.js and Plotly.</p>
          <a href="https://github.com/rofaidaashraf5-blip" className="inline-flex items-center gap-1.5 hover:text-slate-300">
            <Github className="h-3.5 w-3.5" /> Source on GitHub
          </a>
        </div>
      </footer>
    </main>
  );
}
