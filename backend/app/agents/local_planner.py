"""Deterministic planner/composer for the no-API-key mode.

This is a rule-based analyst, not a language model: it inspects the request
keywords and the dataset profile, chooses real tools, then writes sentences
strictly from the numbers those tools returned. Nothing is pre-written.
"""
from __future__ import annotations

import json
import re
from typing import Any

NUM_RE = re.compile(r"-?\d+(?:[.,]\d+)?")

TOP_WORDS = ("top", "best", "worst", "highest", "lowest", "most", "least", "rank", "perform", "compare", "breakdown", "by ", "أفضل", "أعلى", "أقل", "مقارنة", "ترتيب", "المنتج")
TIME_WORDS = ("trend", "over time", "growth", "monthly", "weekly", "yearly", "season", "timeline", "time series", "اتجاه", "شهر", "زمن", "تطور", "سنوي")
ANOMALY_WORDS = ("anomal", "outlier", "unusual", "spike", "abnormal", "شاذ", "غير طبيعي", "شواذ")
CORR_WORDS = ("correlat", "relationship", "relate", "association", "influence", "driver", "علاقة", "ارتباط", "تأثير")
DIST_WORDS = ("distribution", "spread", "histogram", "توزيع")
REPORT_WORDS = ("report", "export", "pdf", "تقرير", "تصدير")
DOC_WORDS = ("document", "doc", "policy", "note", "guide", "description", "ملف", "دليل", "مستند")

METRIC_HINTS = ("revenue", "sales", "amount", "total", "profit", "price", "value", "quantity", "qty", "units", "cost", "spend", "orders")
CATEGORY_HINTS = ("product", "category", "segment", "region", "country", "city", "channel", "customer", "name", "type", "brand", "store", "department")
DATE_HINTS = ("date", "month", "day", "year", "time", "period", "created")


class LocalPlanner:
    def plan(self, *, request: str, profile: dict, results: list[dict], history: list[dict]) -> dict:
        if not profile:
            return {"analysis_goal": "No dataset is attached to this conversation yet.", "steps": []}

        executed = {r.get("tool") for r in results if r.get("status") == "ok"}
        failed = {r.get("tool") for r in results if r.get("status") != "ok"}
        text = (request or "").lower()
        numeric = profile.get("numeric_columns", [])
        categorical = profile.get("categorical_columns", [])
        date_col = profile.get("detected_date_column")
        steps: list[dict[str, Any]] = []
        goal_bits: list[str] = []

        if "inspect_dataset" not in executed:
            steps.append({"agent": "data_understanding", "tool": "inspect_dataset", "arguments": {"include_sample": True}, "reason": "Profile the dataset before analysing it."})

        metric = _pick_metric(numeric, request, profile)
        category = _pick_category(categorical, request, profile)
        wants_top = _any(text, TOP_WORDS) or not _any(text, TIME_WORDS + CORR_WORDS + ANOMALY_WORDS + DIST_WORDS)
        wants_time = _any(text, TIME_WORDS) and bool(date_col) and bool(metric)
        wants_anomaly = _any(text, ANOMALY_WORDS)
        wants_corr = _any(text, CORR_WORDS)
        wants_dist = _any(text, DIST_WORDS)

        if wants_top and category and "group_by_analysis" not in executed and "group_by_analysis" not in failed:
            steps.append({
                "agent": "analysis",
                "tool": "group_by_analysis",
                "arguments": {"group_column": category, "value_column": metric, "agg": "sum", "top_n": 10},
                "reason": f"Rank {category} by {metric or 'row count'} to answer the comparison.",
            })
            goal_bits.append("ranking")
            if category not in failed:
                steps.append({
                    "agent": "visualization",
                    "tool": "generate_visualization",
                    "arguments": {"chart_type": "bar", "x": category, "y": metric, "agg": "sum", "top_n": 10,
                                  "title": f"{metric.title() if metric else 'Rows'} by {category}"},
                    "reason": "Show the ranking as a bar chart.",
                })

        if wants_time and "analyze_time_series" not in executed and "analyze_time_series" not in failed:
            steps.append({
                "agent": "analysis",
                "tool": "analyze_time_series",
                "arguments": {"date_column": date_col, "value_column": metric, "freq": "M", "agg": "sum"},
                "reason": f"Measure how {metric} moves over {date_col}.",
            })
            steps.append({
                "agent": "visualization",
                "tool": "generate_visualization",
                "arguments": {"chart_type": "area", "x": date_col, "y": metric, "agg": "sum", "time_grain": "M",
                              "title": f"{metric.title()} over time"},
                "reason": "Plot the trend so the direction is visible.",
            })
            goal_bits.append("trend")

        if wants_anomaly and "detect_anomalies" not in executed and "detect_anomalies" not in failed:
            steps.append({
                "agent": "analysis",
                "tool": "detect_anomalies",
                "arguments": {"columns": numeric[:4], "method": "zscore", "threshold": 3.0},
                "reason": "Flag rows that sit far outside the normal range.",
            })
            goal_bits.append("anomalies")

        if wants_corr and len(numeric) >= 2 and "calculate_correlations" not in executed and "calculate_correlations" not in failed:
            steps.append({
                "agent": "analysis",
                "tool": "calculate_correlations",
                "arguments": {"columns": numeric[:8], "method": "pearson"},
                "reason": "Find which numeric columns move together.",
            })
            steps.append({"agent": "visualization", "tool": "generate_visualization", "arguments": {"chart_type": "heatmap", "title": "Correlation matrix"}, "reason": "Render the correlation matrix."})
            goal_bits.append("correlations")

        if wants_dist and metric and "get_column_statistics" not in executed:
            steps.append({"agent": "analysis", "tool": "get_column_statistics", "arguments": {"columns": [metric]}, "reason": f"Summarise the distribution of {metric}."})
            steps.append({"agent": "visualization", "tool": "generate_visualization", "arguments": {"chart_type": "histogram", "x": metric, "bins": 30, "title": f"Distribution of {metric}"}, "reason": "Show how the values are distributed."})

        if not steps and metric and "get_column_statistics" not in executed:
            steps.append({"agent": "analysis", "tool": "get_column_statistics", "arguments": {"columns": numeric[:6] or None}, "reason": "Summarise the key numeric columns."})
            steps.append({"agent": "visualization", "tool": "generate_visualization", "arguments": {"chart_type": "histogram", "x": metric, "title": f"Distribution of {metric}"}, "reason": "Show the main metric's distribution."})

        if _any(text, DOC_WORDS):
            steps.append({"agent": "retrieval", "tool": "retrieve_documents", "arguments": {"query": request[:300], "k": 4}, "reason": "Check the uploaded documentation for relevant context."})

        if _any(text, REPORT_WORDS):
            steps.append({"agent": "report", "tool": "generate_report", "arguments": {"title": "DataMind analysis report", "include_charts": True}, "reason": "Compile the findings into a downloadable report."})

        goal = "Answer: " + request.strip()[:220] if request.strip() else "Analyse the dataset."
        if goal_bits:
            goal += f" (focus: {', '.join(dict.fromkeys(goal_bits))})"
        return {"analysis_goal": goal, "steps": steps[:6]}

    # ------------------------------------------------------------------ synthesis
    def synthesize(self, *, request: str, results: list[dict], profile: dict, retrieved: list[dict]) -> dict:
        findings: list[dict[str, Any]] = []
        recommendations: list[dict[str, Any]] = []
        limitations: list[str] = ["Reasoning ran in local deterministic mode (no LLM key): findings are computed from the same tool outputs an LLM would receive."]

        ok = [r for r in results if r.get("status") == "ok"]
        by_tool: dict[str, list[dict]] = {}
        for r in ok:
            by_tool.setdefault(r["tool"], []).append(r)

        for r in by_tool.get("inspect_dataset", [])[:1]:
            p = r["output"].get("profile", {})
            findings.append({
                "kind": "summary",
                "title": "Dataset profile",
                "detail": (
                    f"The dataset holds {p.get('rows', 0):,} rows across {p.get('columns', 0)} columns, "
                    f"{p.get('duplicate_rows', 0):,} duplicate rows and {p.get('missing_pct', 0)}% missing cells "
                    f"(quality score {p.get('quality', {}).get('score', 'n/a')}/100)."
                ),
                "evidence_tool": "inspect_dataset",
            })
            for issue in (p.get("quality", {}).get("issues") or [])[:3]:
                findings.append({"kind": "finding", "title": "Data quality", "detail": issue["message"], "evidence_tool": "inspect_dataset"})

        for r in by_tool.get("group_by_analysis", [])[:2]:
            rows = r["output"].get("rows") or []
            if not rows:
                continue
            top = rows[0]
            metric = r["output"].get("metric", "value")
            group = r["output"].get("group_column", "group")
            findings.append({
                "kind": "finding",
                "title": f"Top {group} by {metric}",
                "detail": f"'{top['group']}' leads with {top['value']:,.2f} ({top['share_pct']}% of the total). The next closest is '{rows[1]['group']}' at {rows[1]['value']:,.2f}." if len(rows) > 1 else f"'{top['group']}' leads with {top['value']:,.2f}.",
                "evidence_tool": "group_by_analysis",
            })
            bottom = rows[-1]
            findings.append({
                "kind": "finding",
                "title": f"Weakest {group}",
                "detail": f"'{bottom['group']}' is last of the top {len(rows)} groups with {bottom['value']:,.2f} ({bottom['share_pct']}% of the total).",
                "evidence_tool": "group_by_analysis",
            })
            recommendations.append({
                "kind": "recommendation",
                "title": f"Protect the {top['group']} segment",
                "detail": f"{top['group']} carries {top['share_pct']}% of {metric}. Losing it would move the headline number more than any other group, so it is the first place to defend and the best template for lifting '{bottom['group']}'.",
            })

        for r in by_tool.get("analyze_time_series", [])[:1]:
            out = r["output"]
            findings.append({
                "kind": "finding",
                "title": "Trend",
                "detail": (
                    f"{out.get('agg')}({out.get('value_column') if out.get('value_column') else 'value'}) is {out.get('trend')}: "
                    f"{out.get('first_value'):,.2f} in the first period to {out.get('last_value'):,.2f} in the last "
                    f"({out.get('change_pct')}% change across {out.get('periods')} periods)."
                ),
                "evidence_tool": "analyze_time_series",
            })
            if out.get("worst_period"):
                findings.append({"kind": "finding", "title": "Weakest period", "detail": f"The sharpest period-over-period drop lands in {out['worst_period']}; the strongest jump is in {out.get('best_period')}.", "evidence_tool": "analyze_time_series"})
            if out.get("trend") == "downward":
                recommendations.append({"kind": "recommendation", "title": "Stop the decline", "detail": f"The series ends {out.get('change_pct')}% below where it started. Check what changed around {out.get('worst_period')} before scaling spend."})

        for r in by_tool.get("detect_anomalies", [])[:1]:
            out = r["output"]
            per = out.get("per_column", {})
            if per:
                worst = max(per.items(), key=lambda kv: kv[1]["anomalies"])
                findings.append({
                    "kind": "finding",
                    "title": "Anomalies",
                    "detail": f"{out.get('total_flagged_rows', 0):,} row(s) were flagged across {len(per)} column(s). '{worst[0]}' has the most: {worst[1]['anomalies']:,} ({worst[1]['share_pct']}% of rows) outside {worst[1]['bounds']['lower']:,.2f} to {worst[1]['bounds']['upper']:,.2f}.",
                    "evidence_tool": "detect_anomalies",
                })
                recommendations.append({"kind": "recommendation", "title": "Review the flagged rows", "detail": f"Check whether the {worst[1]['anomalies']:,} flagged '{worst[0]}' rows are data-entry errors, one-off promotions or a new behaviour before they distort averages."})
                limitations.append(f"Anomalies were detected with {out.get('method')}; the flagged rows are statistical outliers, not automatically errors.")

        for r in by_tool.get("calculate_correlations", [])[:1]:
            pairs = r["output"].get("pairs") or []
            if pairs:
                p = pairs[0]
                findings.append({
                    "kind": "finding",
                    "title": "Strongest relationship",
                    "detail": f"{p['column_a']} and {p['column_b']} move together with a {p['strength']} {r['output'].get('method')} correlation of {p['correlation']:+.3f}.",
                    "evidence_tool": "calculate_correlations",
                })
                if abs(p["correlation"]) >= 0.6:
                    recommendations.append({"kind": "recommendation", "title": "Use the leading indicator", "detail": f"{p['column_a']} is closely tied to {p['column_b']}. Track it as an early warning signal, and test whether changing it moves the other."})
                limitations.append("Correlation is not causation: a strong coefficient shows the two columns move together, not that one causes the other.")

        for r in by_tool.get("get_column_statistics", [])[:1]:
            stats = r["output"].get("statistics", {})
            for col, s in list(stats.items())[:3]:
                if "mean" in s:
                    findings.append({
                        "kind": "finding",
                        "title": f"{col} summary",
                        "detail": f"{col} averages {s['mean']:,.2f} (median {s['median']:,.2f}), ranging {s['min']:,.2f} to {s['max']:,.2f} with a standard deviation of {s['std']:,.2f}.",
                        "evidence_tool": "get_column_statistics",
                    })

        for r in by_tool.get("query_dataset", [])[:2]:
            out = r["output"]
            findings.append({
                "kind": "finding",
                "title": "Query result",
                "detail": f"A SQL query returned {out.get('row_count', 0):,} row(s) over columns {', '.join(out.get('columns', [])[:8])}.",
                "evidence_tool": "query_dataset",
            })

        for r in by_tool.get("execute_safe_python_analysis", [])[:1]:
            findings.append({"kind": "finding", "title": "Custom computation", "detail": (r.get("output", {}).get("purpose") or "A sandboxed Python computation completed and returned a value.")[:400], "evidence_tool": "execute_safe_python_analysis"})

        if retrieved:
            sources = sorted({x["source"] for x in retrieved})
            findings.append({"kind": "finding", "title": "Documentation context", "detail": f"Retrieved {len(retrieved)} passage(s) from {', '.join(sources)} to ground the answer in the uploaded documentation (kept separate from dataset numbers).", "evidence_tool": "retrieve_documents"})

        failures = [r for r in results if r.get("status") != "ok"]
        for f in failures[:3]:
            limitations.append(f"Tool '{f.get('tool')}' failed: {f.get('error')}")

        if not findings:
            findings.append({
                "kind": "summary",
                "title": "No analytical result",
                "detail": "The request did not require a dataset computation. Ask for something like 'which products perform best' or 'show the trend over time'.",
                "evidence_tool": "inspect_dataset",
            })

        summary_parts = [f["detail"] for f in findings if f.get("kind") in ("summary", "finding")][:4]
        summary = " ".join(summary_parts) if summary_parts else "The analysis finished without findings."
        if recommendations:
            summary += " " + recommendations[0]["detail"]
        return {"summary": summary, "findings": findings, "recommendations": recommendations, "limitations": limitations}

    # ------------------------------------------------------------------ critique
    def critique(self, *, request: str, findings: list[dict], results: list[dict]) -> dict:
        evidence = {r["tool"]: json.dumps(r.get("output", {}), default=str) for r in results if r.get("status") == "ok"}
        issues: list[str] = []
        for f in findings:
            tool = f.get("evidence_tool")
            if not tool:
                issues.append(f"'{f.get('title')}' cites no tool.")
                continue
            if tool not in evidence:
                issues.append(f"'{f.get('title')}' cites {tool}, which did not run successfully.")
                continue
            numbers = NUM_RE.findall(str(f.get("detail", "")))
            if numbers and not any(_num_in(n, evidence[tool]) for n in numbers[:6]):
                issues.append(f"'{f.get('title')}' contains numbers that do not appear in the {tool} output.")
        return {"supported": not issues, "issues": issues, "missing_evidence": []}


def _num_in(token: str, haystack: str) -> bool:
    cleaned = token.replace(",", "")
    if cleaned in haystack:
        return True
    try:
        value = float(cleaned)
    except ValueError:
        return False
    for candidate in NUM_RE.findall(haystack):
        try:
            if abs(float(candidate.replace(",", "")) - value) < 1e-6:
                return True
        except ValueError:
            continue
    return False


def _any(text: str, words: tuple[str, ...]) -> bool:
    return any(w in text for w in words)


def _pick_metric(numeric: list[str], request: str, profile: dict) -> str | None:
    if not numeric:
        return None
    lowered = request.lower()
    for c in numeric:
        if c.lower() in lowered:
            return c
    for hint in METRIC_HINTS:
        for c in numeric:
            if hint in c.lower():
                return c
    best, best_std = numeric[0], -1.0
    for c in profile.get("column_profiles", []):
        if c["name"] in numeric and c.get("stats"):
            std = abs(c["stats"].get("std", 0.0))
            if std > best_std:
                best, best_std = c["name"], std
    return best


def _pick_category(categorical: list[str], request: str, profile: dict) -> str | None:
    if not categorical:
        return None
    lowered = request.lower()
    for c in categorical:
        if c.lower() in lowered:
            return c
    for hint in CATEGORY_HINTS:
        for c in categorical:
            if hint in c.lower():
                return c
    for c in profile.get("column_profiles", []):
        if c["name"] in categorical and 2 <= c.get("unique", 0) <= 60:
            return c["name"]
    return categorical[0]
