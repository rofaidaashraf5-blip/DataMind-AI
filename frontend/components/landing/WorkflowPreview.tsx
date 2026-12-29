import { ArrowDown } from "lucide-react";

const STEPS = [
  { name: "Supervisor", detail: "Reads the request and the dataset profile, writes a plan.", tool: "plan" },
  { name: "Data understanding", detail: "Profiles columns, types, missing values and duplicates.", tool: "inspect_dataset" },
  { name: "Analyst", detail: "Runs the analysis: SQL, statistics, trends, anomalies.", tool: "group_by_analysis · analyze_time_series" },
  { name: "Visualization", detail: "Builds Plotly figures from the returned values.", tool: "generate_visualization" },
  { name: "Insight & critic", detail: "Turns results into findings, then verifies every number.", tool: "review" },
];

export default function WorkflowPreview() {
  return (
    <section className="mx-auto max-w-6xl px-6 pb-20">
      <div className="glass overflow-hidden">
        <div className="grid gap-0 lg:grid-cols-[1.1fr_0.9fr]">
          <div className="border-b border-white/5 p-8 lg:border-b-0 lg:border-r">
            <p className="label">Inside a single question</p>
            <h2 className="mt-2 font-display text-2xl font-bold tracking-tight text-slate-100">The workflow, streamed live</h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-400">
              The analyst page shows the same trace the backend recorded: which node ran, which tool it selected, why, how long it took and what
              it returned. No private chain-of-thought, no fake progress bars.
            </p>
            <div className="mt-6 space-y-2">
              {STEPS.map((s, i) => (
                <div key={s.name} className="flex items-start gap-3">
                  <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border border-indigo-400/30 bg-indigo-500/10 text-[11px] font-semibold text-indigo-200">
                    {i + 1}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-slate-200">{s.name}</p>
                    <p className="text-xs text-slate-500">{s.detail}</p>
                  </div>
                  {i < STEPS.length - 1 ? <ArrowDown className="ml-auto h-3.5 w-3.5 text-slate-600" /> : null}
                </div>
              ))}
            </div>
          </div>
          <div className="bg-slate-950/40 p-8 font-mono text-[12px] leading-relaxed text-slate-400">
            <p className="text-slate-500">// trace from a real run</p>
            <p className="mt-3 text-indigo-300">supervisor <span className="text-slate-500">plan</span> <span className="text-teal-300">ok</span> <span className="text-slate-600">412ms</span></p>
            <p className="text-slate-500">↳ planned 3 steps: inspect → group_by → chart</p>
            <p className="mt-2 text-indigo-300">analysis <span className="text-slate-500">inspect_dataset</span> <span className="text-teal-300">ok</span> <span className="text-slate-600">96ms</span></p>
            <p className="mt-2 text-indigo-300">analysis <span className="text-slate-500">group_by_analysis</span> <span className="text-teal-300">ok</span> <span className="text-slate-600">24ms</span></p>
            <p className="text-slate-500">↳ product ranking returned 10 groups</p>
            <p className="mt-2 text-indigo-300">visualization <span className="text-slate-500">generate_visualization</span> <span className="text-teal-300">ok</span> <span className="text-slate-600">241ms</span></p>
            <p className="mt-2 text-indigo-300">insight <span className="text-slate-500">synthesis</span> <span className="text-teal-300">ok</span></p>
            <p className="mt-2 text-indigo-300">critic <span className="text-slate-500">review</span> <span className="text-teal-300">all findings supported</span></p>
            <p className="mt-2 text-indigo-300">respond <span className="text-slate-500">final_answer</span> <span className="text-teal-300">ok</span></p>
          </div>
        </div>
      </div>
    </section>
  );
}
