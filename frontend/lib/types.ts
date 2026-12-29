export type ColumnProfile = {
  name: string;
  dtype: string;
  kind: "numeric" | "categorical" | "datetime" | "boolean" | "text";
  missing: number;
  missing_pct: number;
  unique: number;
  unique_pct: number;
  sample: (string | number)[];
  stats?: { mean: number; median: number; std: number; min: number; max: number; q25: number; q75: number };
  outliers_iqr?: number;
  top_values?: { value: string; count: number }[];
  range?: { min: string; max: string };
};

export type Profile = {
  rows: number;
  columns: number;
  column_names: string[];
  column_profiles: ColumnProfile[];
  numeric_columns: string[];
  categorical_columns: string[];
  datetime_columns: string[];
  duplicate_rows: number;
  missing_cells: number;
  missing_pct: number;
  detected_date_column: string | null;
  candidate_targets: string[];
  quality: { score: number; completeness_pct: number; uniqueness_pct: number; issues: { severity: string; message: string }[] };
  memory_kb: number;
};

export type Dataset = {
  id: string;
  name: string;
  original_filename: string;
  rows: number;
  columns: number;
  size_bytes: number;
  is_demo: boolean;
  created_at: string;
  quality_score?: number | null;
};

export type Chart = {
  id: string;
  title: string;
  chart_type: string;
  explanation: string;
  figure: { data: unknown[]; layout: Record<string, unknown> };
};

export type ToolCall = {
  tool: string;
  status: string;
  arguments: Record<string, unknown>;
  duration_ms: number | null;
  summary: string | null;
  error: string | null;
};

export type Finding = {
  kind?: string;
  title?: string;
  detail?: string;
  evidence_tool?: string;
};

export type TraceEvent = {
  ts: string;
  node: string;
  tool: string;
  status: string;
  duration_ms: number;
  summary: string;
  reason: string;
  round: number;
  error?: string | null;
};

export type AgentResult = {
  run_id?: string;
  conversation_id: string;
  answer: string;
  findings: Finding[];
  charts: Chart[];
  tables: { title: string; columns: string[]; rows: Record<string, unknown>[] }[];
  plan: { agent: string; tool: string; reason: string }[];
  trace: TraceEvent[];
  tool_calls: ToolCall[];
  followups: string[];
  limitations: string[];
  critique: { supported?: boolean; issues?: string[] };
  provider: string;
  provider_mode: string;
  status: string;
  duration_ms: number;
};

export type ProviderStatus = {
  configured_provider: string;
  active_provider: string;
  mode: "llm" | "local";
  model: string;
  api_key_present: boolean;
  demo_mode: boolean;
  message: string;
};

export type AppConfig = {
  app_name: string;
  provider: ProviderStatus;
  limits: { max_upload_mb: number; max_rows: number; allowed_extensions: string[]; python_timeout_seconds: number };
  tools: { name: string; description: string; category: string }[];
  embeddings: string;
};

export type Conversation = { id: string; title: string; dataset_id: string | null; created_at: string; message_count: number };
export type ReportItem = { id: string; title: string; dataset_id: string | null; created_at: string; summary: string; formats: string[] };
export type Message = { id: string; role: "user" | "assistant"; content: string; payload: Record<string, unknown>; created_at: string };
