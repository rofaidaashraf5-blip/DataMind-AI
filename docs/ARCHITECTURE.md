# Architecture

## Request lifecycle

```
POST /api/agent/stream
  └─ session resolved from X-Session-Id
     └─ conversation created/reused, history loaded (last 8 messages)
        └─ LangGraph StateGraph invoked
           ├─ supervisor        → provider.plan() → steps[]
           ├─ <specialist node> → execute_tool(tool, args)  (per step)
           ├─ …                 → repeat until the plan is exhausted
           ├─ supervisor        → optional second round after seeing results
           ├─ synthesis         → provider.synthesize() → findings, recommendations
           ├─ critic            → provider.critique() → supported? issues[]
           ├─ (supervisor)      → one corrective replan if the critic objected
           └─ respond           → final answer + follow-up suggestions
     └─ run + messages persisted; SSE frames emitted at every node
```

## Shared state (`app/agents/state.py`)

| Field | Meaning |
| --- | --- |
| `session_id`, `conversation_id`, `dataset_id` | isolation keys; tools can only read the dataset in this session |
| `request`, `history` | the question and the recent conversation |
| `dataset_profile` | the real profile, loaded before planning if not supplied |
| `plan`, `plan_history`, `step_index`, `rounds` | execution plan and position |
| `tool_results` | every call: tool, args, status, output, summary, duration, error |
| `charts`, `tables`, `retrieved` | artifacts produced by tools |
| `findings`, `limitations`, `critique` | synthesis and review output |
| `trace` | user-safe execution trace rendered in the UI |

## Providers

`app/agents/providers.py` defines one interface (`plan`, `synthesize`, `critique`) with four implementations: Gemini, OpenAI, Groq and the local planner. The graph takes the provider as a dependency, so tests run entirely offline. If the configured provider has no key, `get_provider()` logs a warning and returns the local planner; the UI reports the active mode truthfully.

## Tool execution contract

```python
execute_tool(name, arguments, ctx) -> {
  "tool": str, "status": "ok" | "error", "arguments": {...},
  "output": {...}, "summary": str, "duration_ms": float, "error": str | None
}
```

A tool can never raise into the graph: validation errors, execution errors and unexpected exceptions are all captured and recorded, then surfaced in the trace and in the run's limitations.

## Data flow for a dataset

1. `read_upload` validates extension, size and row count, then normalises columns, infers numeric/date types and de-duplicates column names.
2. `save_dataset` writes a canonical CSV plus `profile.json` under `data/datasets/<id>/`, and inserts a `datasets` row.
3. Tools load the canonical CSV through an LRU cache keyed on path + mtime.
4. The demo loader also ingests `demo/data_dictionary.md` into the vector store, scoped to that dataset.

## RAG

- `chunk_text`: recursive character splitting with overlap and sentence-boundary preference.
- Embeddings: Gemini (`gemini-embedding-001`) when a key exists, otherwise signed feature hashing over unigrams/bigrams (deterministic, offline, 512 dims). Every chunk stores its embedder name.
- Search: cosine similarity over the session's chunks, with a small bonus for chunks scoped to the active dataset. Results always carry `source`, and the synthesis prompt tells the model that documentation passages are context, never dataset numbers.

## Persistence

SQLAlchemy models: `datasets`, `conversations`, `messages`, `analysis_runs`, `reports`, `knowledge_documents`, `document_chunks`. SQLite by default (WAL, foreign keys on); `DATABASE_URL` switches to PostgreSQL without code changes.

## Frontend

- App Router with a shared shell (sidebar, top bar, provider status, active dataset).
- The analyst page consumes `/api/agent/stream` with `fetch` + `ReadableStream`, parsing SSE frames and appending trace events as they arrive.
- Charts are rendered by Plotly.js from the figure JSON the backend produced.
- Session id lives in `localStorage` and is sent as `X-Session-Id` on every call.
