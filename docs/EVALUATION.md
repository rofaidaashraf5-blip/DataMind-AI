# Evaluation

## What the tests assert

`cd backend && python -m pytest tests -q` → **46 passed**.

| Area | Tests | What is actually checked |
| --- | --- | --- |
| Dataset processing | 6 | Type inference, duplicate and missing detection, date/target detection, unsupported extension and empty file rejected, JSON parsing, upload round-trip, preview |
| Tools | 15 | Every tool returns real values from the demo data; SQL returns the right aggregates; `DROP TABLE` is rejected; the sandbox computes a real total and refuses `os`, `pathlib` and `open()`; sandbox surfaces `ZeroDivisionError`; unknown tool and invalid arguments return recorded errors |
| Agent routing | 6 | Ranking → `group_by_analysis` + chart; trend → `analyze_time_series`; anomalies → `detect_anomalies`; correlation → `calculate_correlations`; report request → `generate_report`; no dataset → no tool steps |
| Full workflow | 5 | A single request runs 8 tools, produces ≥2 charts, every call status `ok`, and the top-product revenue in the findings equals the value computed independently from the dataframe; the trace contains supervisor/insight/critic/respond with durations; a follow-up question keeps its conversation context; a deliberately broken step fails without killing the run and a later step still succeeds |
| Hallucination control | 2 | The critic flags a finding containing a number that is absent from the cited tool output, and accepts a grounded one |
| RAG | 4 | Chunking covers the text, retrieval returns the right passage with its source filename, retrieval is session-scoped, upload + search endpoints work |
| API | 8 | Health/config, run persistence, second turn appends to the same conversation, report generation and HTML/CSV/MD download, cross-session isolation (404 and empty listing), missing session header rejected, SSE emits start/node/result frames |

## Why the tests can be trusted

- They run against the **real** FastAPI app with the **real** demo dataset and the **real** tool implementations. Only the LLM is replaced, by the deterministic local planner, which is itself a supported production mode.
- Assertions compare tool output to independently recomputed pandas results (for example, the maximum product revenue), not to hardcoded strings.
- The agent test asserts `critique["supported"] is True`, i.e. the run's own reviewer agrees every number is traceable.

## Manual verification performed

- Full agent run on the demo dataset: 8 tool calls, 3 Plotly charts, 13 findings, critic clean, ~0.5 s.
- SSE stream inspected frame by frame in the browser network panel while the UI rendered each node.
- Screenshots in `docs/screenshots/` were captured from the running production build (Next.js `npm run build && npm start`) driven by a headless Chrome script, then inspected.

## Limitations of this evaluation

- No benchmark dataset with ground-truth answers yet; correctness is asserted on the demo data and on tool-level invariants.
- LLM-provider paths (Gemini/OpenAI/Groq) are implemented but were exercised only when a key is present; the automated suite runs the local planner to stay offline and deterministic.
- The critic is a strong heuristic (number traceability), not a proof. It catches invented figures; it cannot catch a mis-chosen-but-correctly-computed metric.
- Performance is measured casually (sub-second on 3k rows); no load testing on large datasets yet.
