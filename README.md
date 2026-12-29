# DataMind AI — Your Autonomous Data Analyst

**Upload a dataset. Ask a question in plain language. Watch an agent plan its work, run real analysis tools, chart what it found, review itself, and explain what to do next.**

**Live demo:** <https://datamind-ai-8z09.onrender.com>. No install, works on a phone. It runs on Render's free tier, so after 15 minutes without traffic the instance sleeps and the next visit can take about a minute to wake.

DataMind AI is not a dashboard and not a chatbot wrapper. The backend is a [LangGraph](https://langchain-ai.github.io/langgraph/) state machine that selects tools per request, executes them against the real uploaded data, records every tool call with its arguments, duration and output, and only then writes an answer — which a critic node checks against the tool output before it reaches you.

![Landing page](docs/screenshots/01-landing.png)

---

## The problem

Analysts spend most of their time on the first 60% of an analysis: profiling the data, choosing the right cut, running it, and drawing the chart. That work is repetitive, but it is also where most mistakes happen — a wrong join, a percentage computed off the wrong denominator, a confident sentence with no number behind it.

A useful AI analyst has to do three things at once: **actually run the analysis**, **show its work**, and **refuse to answer beyond its evidence**. DataMind AI is built around those three constraints.

## What it does

1. **Profiles the dataset before analysing it.** Column types, missing values, duplicates, cardinality, candidate date and target columns, a quality score and a list of concrete issues.
2. **Plans per request.** A supervisor node reads the question plus the profile and decides which tools to call. "Which product performs best" routes to a group-by and a bar chart; "how did revenue trend" routes to a time-series aggregation and an area chart; "are there unusual orders" routes to anomaly detection. Small talk routes to no tools at all.
3. **Executes real tools and streams the trace.** Eleven registered tools, each with a Pydantic-validated argument schema. The UI shows the node, the tool, the reason, the duration and the result as they happen — over server-sent events, not a fake progress bar.
4. **Charts come from the data.** Plotly figures are built inside the backend from the values the analysis tools returned. The browser renders the figure object; it never invents a chart.
5. **Reviews itself.** An insight node turns tool output into findings and recommendations; a critic node verifies each finding's numbers against the tool output that produced it and flags unsupported claims.
6. **Remembers the session.** Conversations, dataset context and analysis history persist, so follow-up questions build on the previous run.
7. **Exports.** One tool call compiles the run into HTML, PDF, Markdown and a findings CSV, with methodology and limitations included.

![AI analyst](docs/screenshots/05-analyst.png)

## Architecture

```
┌──────────────────────────────┐        ┌───────────────────────────────────────────┐
│  Next.js 14 (App Router)     │        │  FastAPI                                  │
│  React · TS · Tailwind       │  REST  │                                           │
│  Framer Motion · Plotly      │◄──────►│  api/  datasets · agent · conversations    │
│                              │  SSE   │        documents · reports · health        │
│  Landing · Overview          │        │                                           │
│  Analyst · Datasets          │        │  agents/  LangGraph StateGraph             │
│  History · Reports · Settings│        │    supervisor → data_understanding        │
└──────────────────────────────┘        │    → analysis → visualization             │
                                        │    → insight → critic → respond           │
                                        │                                           │
                                        │  tools/  11 schema-validated tools        │
                                        │  rag/    chunk · embed · cosine search    │
                                        │  services/ profiling · reports · demo     │
                                        │  SQLite (Postgres-ready) via SQLAlchemy   │
                                        └───────────────────────────────────────────┘
```

### The agent workflow

```mermaid
stateDiagram-v2
    [*] --> supervisor
    supervisor --> data_understanding: plan step = inspect
    supervisor --> analysis: plan step = statistics / SQL / anomalies
    supervisor --> visualization: plan step = chart
    supervisor --> retrieval: plan step = documentation
    supervisor --> report: plan step = export
    supervisor --> synthesis: nothing left to run
    data_understanding --> supervisor: next step
    analysis --> supervisor: next step
    visualization --> supervisor: next step
    retrieval --> supervisor: next step
    report --> supervisor: next step
    synthesis --> critic
    critic --> supervisor: unsupported claim, replan (max 1)
    critic --> respond
    respond --> [*]
```

Shared state carries the session and dataset ids, the request, the profile, the plan and step index, every tool result, retrieved passages, findings, critique, limitations and the trace. Routing is conditional on the plan, and the supervisor can request a second round of tools after seeing the first round's results.

### The tools

| Tool | What it actually does |
| --- | --- |
| `inspect_dataset` | Profile: types, missing, duplicates, cardinality, date/target detection, quality score |
| `get_column_statistics` | Mean/median/std/quartiles/skew, top categories, missing share |
| `query_dataset` | DuckDB SQL over the dataframe, SELECT-only, DDL/write keywords rejected |
| `execute_safe_python_analysis` | Pandas/numpy code in a separate process with rlimits, blocked OS/network imports, no `open()` |
| `calculate_correlations` | Pearson/Spearman/Kendall matrix plus strongest pairs |
| `detect_anomalies` | z-score, IQR or isolation forest, with bounds and extreme rows |
| `analyze_time_series` | Resample by day/week/month/quarter/year, growth, best/worst period |
| `group_by_analysis` | Rank categories by a metric or count, with share of total |
| `generate_visualization` | Plotly figure built from real values (bar, line, area, scatter, histogram, box, pie, heatmap) |
| `retrieve_documents` | Chunked, embedded document retrieval with source citations |
| `generate_report` | Markdown + styled HTML + PDF + findings CSV |

## Screenshots

| Overview | Dataset workspace |
| --- | --- |
| ![Overview](docs/screenshots/02-overview.png) | ![Dataset](docs/screenshots/03-dataset.png) |

| Reports | Settings |
| --- | --- |
| ![Reports](docs/screenshots/06-reports.png) | ![Settings](docs/screenshots/04-settings.png) |

| History | Mobile analyst |
| --- | --- |
| ![History](docs/screenshots/07-history.png) | ![Mobile](docs/screenshots/08-mobile-analyst.png) |

## Tech stack

| Layer | Choice |
| --- | --- |
| Frontend | Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, Framer Motion, Lucide, Plotly.js |
| Backend | Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2 |
| Agent | LangGraph 0.2 (`StateGraph`, conditional edges, shared state), LangChain Core |
| LLM | Google Gemini (default, free tier), OpenAI, Groq, or a local deterministic planner |
| Data | Pandas, NumPy, SciPy, scikit-learn, DuckDB, Plotly |
| RAG | Recursive chunking, embeddings (Gemini or offline hashing), SQLite vector store with cosine search |
| Storage | SQLite by default, PostgreSQL via `DATABASE_URL` |
| Infra | Docker Compose, environment variables, pytest |

## Quick start

### 1. Backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

cp .env.example .env          # optional: add GEMINI_API_KEY here
cd backend
uvicorn app.main:app --reload --port 8000
```

API docs: http://127.0.0.1:8000/docs · health: http://127.0.0.1:8000/api/health

### 2. Frontend

```bash
cd frontend
npm install
npm run dev            # http://localhost:3000
```

The frontend proxies `/api/*` to `http://127.0.0.1:8000` (override with `BACKEND_URL`).

### 3. Or run both with Docker

```bash
docker compose up --build
# frontend http://localhost:3000 · backend http://localhost:8000
```

### 4. Try it

Open http://localhost:3000, click **Explore the demo dataset**, then ask:

> Analyze business performance: best products, revenue trend and unusual orders

You should see the supervisor plan, `inspect_dataset` run, the group-by and time-series tools execute, three charts render from real values, and the critic report that every finding is supported.

## Getting a free Gemini key (optional)

Without any key the app runs the whole pipeline with the **local deterministic planner**: a rule-based analyst that reads the request and the profile, chooses the same real tools, and writes sentences only from the numbers those tools returned. It is labelled "local deterministic" in the UI — it is not presented as an LLM.

To switch the reasoning to Gemini:

1. Go to <https://aistudio.google.com/apikey> and sign in with a Google account.
2. Create an API key (free tier, no card).
3. In `.env`: `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=your-key`.
4. Restart the backend. `GET /api/config` will report `mode: "llm"`.

Keys are read only by the backend from the environment; the browser never sees them.

## Environment variables

See [`.env.example`](.env.example). The important ones:

| Variable | Default | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `gemini` | `gemini` \| `openai` \| `groq` \| `local` |
| `GEMINI_API_KEY` | — | Google AI Studio key |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Any Gemini model id |
| `EMBEDDING_PROVIDER` | `auto` | Gemini embeddings if a key exists, else offline hashing |
| `DATAMIND_DATA_DIR` | `data` | Datasets, reports, SQLite database |
| `DATABASE_URL` | SQLite under the data dir | Point at PostgreSQL for deployment |
| `MAX_UPLOAD_MB` / `MAX_ROWS` | `25` / `500000` | Upload guards |
| `PYTHON_TIMEOUT_SECONDS` | `15` | Sandbox wall clock |

## API surface

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health`, `/api/config` | Liveness, provider status, tool catalog, limits |
| POST | `/api/datasets/upload` | Upload CSV/XLSX/JSON (validated, profiled) |
| POST | `/api/datasets/demo` | Load the synthetic demo dataset |
| GET | `/api/datasets`, `/api/datasets/{id}`, `/preview`, `/profile` | Dataset management |
| POST | `/api/conversations` · GET `/api/conversations` | Conversation management |
| POST | `/api/agent/run` | Blocking analysis |
| POST | `/api/agent/stream` | Server-sent events: node, tool, result |
| GET | `/api/agent/runs/{id}` | Full trace of a run |
| POST | `/api/documents/upload` · GET `/api/documents/search` | RAG ingestion and retrieval |
| GET | `/api/reports`, `/api/reports/{id}/download?format=html\|pdf\|md\|csv` | Report export |

Every request carries an `X-Session-Id`; datasets, conversations, documents and reports are scoped to it.

## Testing

```bash
cd backend && python -m pytest tests -q
```

**46 tests pass.** They cover dataset profiling and upload validation, every analysis tool, SQL injection blocking, sandbox escape attempts, agent routing per question type, a full graph run against the demo data, follow-up turns, deliberate tool failure, critic detection of a fabricated number, RAG retrieval with citations and session scoping, the REST endpoints, SSE streaming, report download and cross-session isolation.

The tests use the local planner, so they run offline and deterministically. See [docs/EVALUATION.md](docs/EVALUATION.md) for what is measured and how, and for the honest limitations.

## Engineering decisions

- **LangGraph, not a prompt chain.** The workflow needs conditional routing (a chart only after the numbers exist), a second planning round (decide whether more tools are needed), and a corrective loop after review. A graph expresses those edges; a chain does not.
- **Tools are the contract.** The model never touches the dataframe. It names a tool and passes JSON arguments; the registry validates them with Pydantic and returns a structured result. Unknown tools and invalid arguments come back as recorded errors, not exceptions.
- **The critic verifies numbers, not vibes.** Each finding names the tool that produced it. The critic re-checks that the numbers in the finding appear in that tool's output — the cheapest reliable defence against a fluent wrong answer.
- **The sandbox is a separate process.** Whitelisted environment, blocked OS/network modules, no `open()`, CPU/memory/file-size rlimits and a wall-clock timeout. It is defence in depth for a single-user local tool, not a hostile multi-tenant jail — see the limitations.
- **Offline-first RAG.** Hashing embeddings mean retrieval works with zero API keys and zero model downloads; the embedder name is stored with every vector so a mixed index is detectable.
- **Demo mode is honest.** With no LLM key the UI says "local deterministic", and the pipeline still executes the same graph and the same tools. Nothing is faked to look smarter than it is.

## Project structure

```
datamind-ai/
├── backend/
│   ├── app/
│   │   ├── agents/        # LangGraph state, nodes, graph, providers, local planner
│   │   ├── api/routes/    # health, datasets, conversations, agent, documents, reports
│   │   ├── core/          # settings, logging, errors
│   │   ├── rag/           # chunking, embeddings, vector store
│   │   ├── services/      # dataset profiling, reports, demo loader
│   │   ├── tools/         # registry + the eleven tools + sandbox worker
│   │   ├── db.py, models.py, main.py
│   ├── demo/              # synthetic dataset + data dictionary
│   ├── scripts/           # demo data generator
│   └── tests/             # 46 tests
├── frontend/
│   ├── app/               # landing + /app shell pages
│   ├── components/        # landing, shell, analyst, ui
│   ├── lib/               # api client, types, session, active dataset
│   └── scripts/           # screenshot runner
├── docs/                  # architecture, evaluation, screenshots
├── docker-compose.yml
└── .env.example
```

## Limitations

- **The sandbox is not a container.** It isolates the analysis code from the API process and blocks the obvious escape routes, but a determined attacker with code execution inside the same container is out of scope. For multi-tenant use, run the worker in a locked-down container or a gVisor/Firecracker sandbox.
- **Local planner mode is rule-based.** It covers the common analytical shapes (ranking, trend, anomaly, correlation, distribution, report) but it does not understand arbitrary phrasing the way an LLM does. With a Gemini key, planning and synthesis become model-driven.
- **Single-user sessions, no auth.** Session ids isolate data, but there is no login. Add auth and per-user storage before exposing it publicly.
- **Excel/JSON are converted to CSV on ingest.** Very large workbooks and exotic encodings may lose formatting nuance; the canonical copy is the CSV.
- **PDF export** renders text, tables and chart captions with ReportLab; charts themselves are in the HTML report as interactive figures, not embedded as images.
- **Demo data is synthetic** and labelled as such everywhere it appears.

## Future improvements

- Auth + team workspaces, with per-user storage quotas.
- Real container sandbox for the Python tool, plus a network egress deny-list.
- Model-driven tool calling via native function calling instead of JSON planning prompts.
- Vector database (pgvector/Qdrant) once documents outgrow SQLite.
- Scheduled analyses and alerts ("tell me when this metric drops 10%").
- Chart-to-narrative improvements: annotate the peak/valley directly on the figure.

## License

MIT.
