"""LangGraph nodes. Each node is a pure function of the shared state."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

from ..core.logging import get_logger
from ..tools import TOOLS, ToolContext, execute_tool, tool_catalog
from .local_planner import LocalPlanner
from .providers import LLMError, LLMProvider, LocalProvider
from .state import AgentState

log = get_logger(__name__)
_local = LocalPlanner()

AGENT_TOOLS = {
    "data_understanding": {"inspect_dataset"},
    "analysis": {"get_column_statistics", "query_dataset", "calculate_correlations", "detect_anomalies", "analyze_time_series", "group_by_analysis", "execute_safe_python_analysis"},
    "visualization": {"generate_visualization"},
    "retrieval": {"retrieve_documents"},
    "report": {"generate_report"},
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ctx(state: AgentState) -> ToolContext:
    ctx = ToolContext(
        session_id=state["session_id"],
        dataset_id=state.get("dataset_id"),
        conversation_id=state.get("conversation_id"),
    )
    ctx.artifacts.update(
        {
            "charts": list(state.get("charts") or []),
            "tables": list(state.get("tables") or []),
            "findings": list(state.get("findings") or []),
            "plan": [dict(s) for s in state.get("plan") or []],
            "trace": list(state.get("trace") or []),
            "request": state.get("request", ""),
            "provider": state.get("provider", "local"),
            "limitations": list(state.get("limitations") or []),
        }
    )
    return ctx


def _merge_artifacts(state: AgentState, ctx: ToolContext) -> dict[str, Any]:
    return {
        "charts": ctx.artifacts.get("charts", []),
        "tables": ctx.artifacts.get("tables", []),
        "findings": ctx.artifacts.get("findings", []),
        "limitations": ctx.artifacts.get("limitations", []),
    }


def _event(state: AgentState, **kw: Any) -> dict[str, Any]:
    base = {"ts": _now(), "round": state.get("rounds", 1)}
    base.update(kw)
    return base


# --------------------------------------------------------------------------- plan
def make_plan_node(provider: LLMProvider):
    def plan_node(state: AgentState) -> AgentState:
        started = time.perf_counter()
        results = state.get("tool_results", [])
        try:
            plan = provider.plan(
                request=state.get("request", ""),
                profile=state.get("dataset_profile") or {},
                tools=tool_catalog(),
                previous_results=results,
                history=state.get("history", []),
            )
        except LLMError as exc:
            log.warning("provider planning failed (%s); falling back to the local planner", exc)
            plan = _local.plan(request=state.get("request", ""), profile=state.get("dataset_profile") or {}, results=results, history=state.get("history", []))
            plan.setdefault("limitations", [])
        steps = []
        for raw in plan.get("steps", []):
            tool = raw.get("tool")
            if tool not in TOOLS:
                continue
            agent = raw.get("agent") if raw.get("agent") in AGENT_TOOLS else _agent_for_tool(tool)
            steps.append({"agent": agent, "tool": tool, "arguments": raw.get("arguments") or {}, "reason": (raw.get("reason") or "")[:240]})
        trace = list(state.get("trace", []))
        trace.append(
            _event(
                state,
                node="supervisor",
                tool="plan",
                status="ok",
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
                summary=f"Planned {len(steps)} step(s)." if steps else "No further tools needed.",
                reason=plan.get("analysis_goal", ""),
            )
        )
        rounds = state.get("rounds", 0) + 1
        return {
            **state,
            "plan": steps,
            "plan_history": list(state.get("plan_history", [])) + steps,
            "step_index": 0,
            "analysis_goal": plan.get("analysis_goal", state.get("analysis_goal", "")),
            "rounds": rounds,
            "plan_complete": len(steps) == 0,
            "trace": trace,
            "limitations": list(dict.fromkeys(list(state.get("limitations", [])) + list(plan.get("limitations", [])))),
        }

    return plan_node


def _agent_for_tool(tool: str) -> str:
    for agent, tools in AGENT_TOOLS.items():
        if tool in tools:
            return agent
    return "analysis"


# --------------------------------------------------------------- step execution
def _run_current_step(state: AgentState) -> AgentState:
    plan = state.get("plan", [])
    idx = state.get("step_index", 0)
    trace = list(state.get("trace", []))
    if idx >= len(plan):
        return {**state, "plan_complete": True}
    step = plan[idx]
    tool = step.get("tool", "")
    ctx = _ctx(state)
    result = execute_tool(tool, step.get("arguments", {}), ctx)
    results = list(state.get("tool_results", [])) + [result]
    trace.append(
        _event(
            state,
            node=step.get("agent", "analysis"),
            tool=tool,
            status=result.get("status", "error"),
            duration_ms=result.get("duration_ms", 0.0),
            summary=(result.get("summary") or result.get("error") or "")[:400],
            reason=step.get("reason", ""),
            error=result.get("error"),
        )
    )
    limitations = list(state.get("limitations", []))
    if result.get("status") != "ok" and result.get("error"):
        limitations.append(f"Tool '{tool}' failed: {result['error']}")
    return {
        **state,
        "step_index": idx + 1,
        "tool_results": results,
        "trace": trace,
        "limitations": list(dict.fromkeys(limitations)),
        **_merge_artifacts(state, ctx),
    }


def data_understanding_node(state: AgentState) -> AgentState:
    new_state = _run_current_step(state)
    profile = state.get("dataset_profile") or {}
    for r in new_state.get("tool_results", []):
        if r.get("tool") == "inspect_dataset" and r.get("status") == "ok":
            profile = r.get("output", {}).get("profile", profile)
    return {**new_state, "dataset_profile": profile}


def analysis_node(state: AgentState) -> AgentState:
    return _run_current_step(state)


def visualization_node(state: AgentState) -> AgentState:
    return _run_current_step(state)


def retrieval_node(state: AgentState) -> AgentState:
    new_state = _run_current_step(state)
    retrieved = list(state.get("retrieved", []))
    for r in new_state.get("tool_results", []):
        if r.get("tool") == "retrieve_documents" and r.get("status") == "ok":
            retrieved.extend(r.get("output", {}).get("results", []))
    return {**new_state, "retrieved": retrieved}


def report_node(state: AgentState) -> AgentState:
    """Run a planned report step, or defer it until the findings exist.

    The report is compiled from the findings, and findings only exist after the
    synthesis node has run. A report step reached before that point is therefore
    deferred to the post-critic report stage instead of writing a document with
    an empty findings section.
    """
    findings = [f for f in state.get("findings", []) if f.get("kind") in ("finding", "insight", "summary")]
    plan = state.get("plan", [])
    idx = state.get("step_index", 0)
    if not findings and idx < len(plan) and plan[idx].get("tool") == "generate_report":
        return {**state, "step_index": idx + 1, "report_pending": True, "report_step": dict(plan[idx])}
    new_state = _run_current_step(state)
    return {**new_state, "report_pending": False, "report_done": True}


def report_stage_node(state: AgentState) -> AgentState:
    """Write the deferred report after synthesis and the critic pass.

    By this point the findings, recommendations and limitations are in the state,
    so the report is compiled from real content rather than from nothing.
    """
    step = state.get("report_step") or {"tool": "generate_report", "arguments": {}, "reason": "Compile the findings into a downloadable report."}
    ctx = _ctx(state)
    result = execute_tool("generate_report", step.get("arguments", {}), ctx)
    results = list(state.get("tool_results", [])) + [result]
    trace = list(state.get("trace", []))
    trace.append(
        _event(
            state,
            node="report",
            tool="generate_report",
            status=result.get("status", "error"),
            duration_ms=result.get("duration_ms", 0.0),
            summary=(result.get("summary") or result.get("error") or "")[:400],
            reason=step.get("reason", ""),
            error=result.get("error"),
        )
    )
    limitations = list(state.get("limitations", []))
    if result.get("status") != "ok" and result.get("error"):
        limitations.append(f"Tool 'generate_report' failed: {result['error']}")
    return {
        **state,
        "tool_results": results,
        "trace": trace,
        "limitations": list(dict.fromkeys(limitations)),
        "report_pending": False,
        "report_done": True,
        **_merge_artifacts(state, ctx),
    }


# ------------------------------------------------------------------ synthesis
def make_synthesis_node(provider: LLMProvider):
    def synthesis_node(state: AgentState) -> AgentState:
        started = time.perf_counter()
        results = state.get("tool_results", [])
        try:
            data = provider.synthesize(
                request=state.get("request", ""),
                results=results,
                profile=state.get("dataset_profile") or {},
                retrieved=state.get("retrieved", []),
            )
        except LLMError as exc:
            log.warning("synthesis failed (%s); using local composer", exc)
            data = _local.synthesize(request=state.get("request", ""), results=results, profile=state.get("dataset_profile") or {}, retrieved=state.get("retrieved", []))
            data.setdefault("limitations", []).append(f"The LLM synthesis call failed ({exc}); findings were composed locally from the same tool results.")

        findings = list(state.get("findings", []))
        for f in data.get("findings", []):
            findings.append({**f, "kind": f.get("kind", "finding")})
        for r in data.get("recommendations", []):
            findings.append({**r, "kind": "recommendation"})
        if data.get("summary") and not any(f.get("kind") == "summary" for f in findings):
            findings.insert(0, {"kind": "summary", "title": "Summary", "detail": data["summary"], "evidence_tool": "synthesis"})

        trace = list(state.get("trace", []))
        trace.append(
            _event(
                state,
                node="insight",
                tool="synthesis",
                status="ok",
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
                summary=f"Produced {len(data.get('findings', []))} finding(s) and {len(data.get('recommendations', []))} recommendation(s).",
                reason="Convert tool results into findings and recommendations.",
            )
        )
        return {
            **state,
            "findings": findings,
            "final_answer": data.get("summary", ""),
            "limitations": list(dict.fromkeys(list(state.get("limitations", [])) + list(data.get("limitations", [])))),
            "trace": trace,
        }

    return synthesis_node


# ---------------------------------------------------------------------- critic
def make_critic_node(provider: LLMProvider):
    def critic_node(state: AgentState) -> AgentState:
        started = time.perf_counter()
        findings = [f for f in state.get("findings", []) if f.get("kind") in ("finding", "summary", "insight")]
        if not findings:
            return {**state, "critique": {"supported": True, "issues": []}}
        try:
            critique = provider.critique(request=state.get("request", ""), findings=findings, results=state.get("tool_results", []))
        except LLMError as exc:
            log.warning("critique failed (%s); using local verifier", exc)
            critique = _local.critique(request=state.get("request", ""), findings=findings, results=state.get("tool_results", []))
        trace = list(state.get("trace", []))
        trace.append(
            _event(
                state,
                node="critic",
                tool="review",
                status="ok" if critique.get("supported", True) else "warning",
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
                summary=("All findings are supported by tool output." if critique.get("supported", True) else f"{len(critique.get('issues', []))} unsupported claim(s) flagged."),
                reason="Check every finding against the executed tool results.",
            )
        )
        return {**state, "critique": critique, "critique_rounds": state.get("critique_rounds", 0) + 1, "trace": trace}

    return critic_node


# --------------------------------------------------------------------- respond
def respond_node(state: AgentState) -> AgentState:
    findings = state.get("findings", [])
    summary = state.get("final_answer") or next((f["detail"] for f in findings if f.get("kind") == "summary"), "")
    if not summary:
        summary = "I could not produce an analysis for this request. Try asking about a specific column, a ranking, a trend or anomalies."
    critique = state.get("critique") or {}
    if critique.get("issues"):
        summary += "\n\nReview notes: " + "; ".join(critique["issues"][:3])
    status = "completed"
    if state.get("error"):
        status = "failed"
    trace = list(state.get("trace", []))
    trace.append(_event(state, node="respond", tool="final_answer", status="ok", duration_ms=0.0, summary="Answer assembled from verified findings.", reason="Return the final response."))
    return {**state, "final_answer": summary, "status": status, "followups": suggest_followups(state), "trace": trace}


def suggest_followups(state: AgentState) -> list[str]:
    profile = state.get("dataset_profile") or {}
    numeric = profile.get("numeric_columns", [])
    metric_hints = ("revenue", "sales", "amount", "profit", "total", "value", "price", "units", "quantity")
    numeric = sorted(numeric, key=lambda c: next((i for i, h in enumerate(metric_hints) if h in c.lower()), len(metric_hints)))
    categorical = profile.get("categorical_columns", [])
    date_col = profile.get("detected_date_column")
    suggestions: list[str] = []
    if categorical and numeric:
        suggestions.append(f"Which {categorical[0]} has the highest {numeric[0]}?")
    if date_col and numeric:
        suggestions.append(f"How did {numeric[0]} change over time?")
    if len(numeric) >= 2:
        suggestions.append(f"Is there a relationship between {numeric[0]} and {numeric[1]}?")
    if numeric:
        suggestions.append(f"Are there unusual values in {numeric[0]}?")
    suggestions.append("Generate a report of this analysis.")
    return suggestions[:4]


# -------------------------------------------------------------------- routing
def route_from_supervisor(state: AgentState) -> str:
    if state.get("error"):
        return "respond"
    plan = state.get("plan") or []
    if not plan:
        return "synthesis"
    return _route_for_step(plan[0])


def route_next_step(state: AgentState) -> str:
    plan = state.get("plan") or []
    idx = state.get("step_index", 0)
    if idx >= len(plan):
        if state.get("rounds", 0) < state.get("max_rounds", 2) and not state.get("plan_complete", False):
            return "supervisor"
        return "synthesis"
    return _route_for_step(plan[idx])


def _route_for_step(step: dict) -> str:
    agent = step.get("agent", "analysis")
    return agent if agent in ("data_understanding", "analysis", "visualization", "retrieval", "report") else "analysis"


def route_after_critic(state: AgentState) -> str:
    critique = state.get("critique") or {}
    issues = critique.get("issues") or []
    rounds = state.get("critique_rounds", 0)
    if issues and rounds < 2 and not state.get("error"):
        # one corrective planning pass, then answer with the caveat attached
        return "supervisor"
    if state.get("report_pending") and not state.get("report_done") and not state.get("error"):
        # the plan asked for a report; write it now that the findings exist
        return "report_stage"
    return "respond"
