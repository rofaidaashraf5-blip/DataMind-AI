import { Boxes, ChartNoAxesCombined, FileText, GitBranch, ShieldCheck, Sparkles } from "lucide-react";

const FEATURES = [
  {
    icon: GitBranch,
    title: "A real agent, not a prompt",
    body: "A LangGraph state machine routes each request: supervisor, data understanding, analyst, visualization, insight and critic. You see every node that ran.",
    tone: "text-indigo-300",
  },
  {
    icon: Boxes,
    title: "Eleven working tools",
    body: "Inspection, SQL, statistics, correlations, anomaly detection, time series, sandboxed Python, charts, RAG retrieval and report generation, all schema-validated.",
    tone: "text-violet-300",
  },
  {
    icon: ChartNoAxesCombined,
    title: "Charts from real values",
    body: "Every figure is a Plotly object built from the dataset inside the backend. Nothing is mocked in the browser.",
    tone: "text-teal-300",
  },
  {
    icon: ShieldCheck,
    title: "Grounded by review",
    body: "A critic pass checks each finding against the tool output that produced it and flags unsupported numbers before you see the answer.",
    tone: "text-rose-300",
  },
  {
    icon: FileText,
    title: "Reports you can send",
    body: "One click compiles the analysis into HTML, PDF, Markdown and a findings CSV, with methodology and limitations included.",
    tone: "text-amber-300",
  },
  {
    icon: Sparkles,
    title: "Memory that follows you",
    body: "Conversation and dataset context persist, so follow-up questions build on the analysis you already ran.",
    tone: "text-indigo-300",
  },
];

export default function FeatureGrid() {
  return (
    <section className="mx-auto max-w-6xl px-6 py-16">
      <div className="mb-8 flex flex-col gap-2">
        <p className="label">Why it is different</p>
        <h2 className="font-display text-3xl font-bold tracking-tight text-slate-100">AI engineering you can inspect</h2>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map((f) => (
          <div key={f.title} className="glass card-hover p-6">
            <f.icon className={`h-6 w-6 ${f.tone}`} />
            <h3 className="mt-4 font-display text-base font-semibold text-slate-100">{f.title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">{f.body}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
