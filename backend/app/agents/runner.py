"""Executes the graph and exposes both a blocking run and a streaming run."""
from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any

from ..core.logging import get_logger
from .graph import build_graph
from .providers import LLMProvider, get_provider, provider_status
from .state import AgentState

log = get_logger(__name__)


def _resolve_profile(dataset_id: str | None, profile: dict | None) -> dict:
    """The graph always starts from a real dataset profile, never an empty guess."""
    if profile:
        return profile
    if not dataset_id:
        return {}
    from ..db import SessionLocal
    from ..models import Dataset

    with SessionLocal() as db:
        row = db.get(Dataset, dataset_id)
        if row is not None and row.profile_json:
            return row.profile_json
    from ..services.dataset_service import load_dataframe, profile_dataframe

    try:
        return profile_dataframe(load_dataframe(dataset_id))
    except Exception:  # noqa: BLE001 - a missing dataset surfaces through the tools
        return {}


def _initial_state(*, session_id: str, conversation_id: str, dataset_id: str | None, request: str, history: list[dict], profile: dict, provider: LLMProvider) -> AgentState:
    return AgentState(
        session_id=session_id,
        conversation_id=conversation_id,
        dataset_id=dataset_id,
        request=request,
        history=history or [],
        dataset_profile=profile or {},
        plan=[],
        plan_history=[],
        step_index=0,
        rounds=0,
        max_rounds=2,
        plan_complete=False,
        tool_results=[],
        retrieved=[],
        charts=[],
        tables=[],
        findings=[],
        report_pending=False,
        report_done=False,
        limitations=[],
        critique={},
        critique_rounds=0,
        final_answer="",
        followups=[],
        status="running",
        error=None,
        trace=[],
        provider=provider.name,
        provider_mode=provider.mode,
        started_at=time.time(),
    )


def _result(state: AgentState) -> dict[str, Any]:
    duration = round((time.time() - state.get("started_at", time.time())) * 1000, 1)
    return {
        "answer": state.get("final_answer", ""),
        "findings": state.get("findings", []),
        "charts": state.get("charts", []),
        "tables": state.get("tables", []),
        "plan": state.get("plan_history", []) or state.get("plan", []),
        "trace": state.get("trace", []),
        "tool_calls": [
            {
                "tool": r.get("tool"),
                "status": r.get("status"),
                "arguments": r.get("arguments"),
                "duration_ms": r.get("duration_ms"),
                "summary": r.get("summary"),
                "error": r.get("error"),
            }
            for r in state.get("tool_results", [])
        ],
        "tool_results": state.get("tool_results", []),
        "followups": state.get("followups", []),
        "limitations": state.get("limitations", []),
        "critique": state.get("critique", {}),
        "retrieved": state.get("retrieved", []),
        "analysis_goal": state.get("analysis_goal", ""),
        "provider": state.get("provider", "local"),
        "provider_mode": state.get("provider_mode", "local"),
        "status": state.get("status", "completed"),
        "duration_ms": duration,
    }


def run_agent(*, session_id: str, conversation_id: str, dataset_id: str | None, request: str, history: list[dict] | None = None, profile: dict | None = None) -> dict[str, Any]:
    provider = get_provider()
    graph = build_graph(provider)
    state = _initial_state(session_id=session_id, conversation_id=conversation_id, dataset_id=dataset_id, request=request, history=history or [], profile=_resolve_profile(dataset_id, profile), provider=provider)
    final = graph.invoke(state, config={"recursion_limit": 60})
    return _result(final)


def stream_agent(*, session_id: str, conversation_id: str, dataset_id: str | None, request: str, history: list[dict] | None = None, profile: dict | None = None) -> Iterator[dict[str, Any]]:
    """Yield real graph events as they happen (used by the SSE endpoint)."""
    provider = get_provider()
    graph = build_graph(provider)
    state = _initial_state(session_id=session_id, conversation_id=conversation_id, dataset_id=dataset_id, request=request, history=history or [], profile=_resolve_profile(dataset_id, profile), provider=provider)
    yield {"type": "start", "provider": provider.name, "mode": provider.mode, "request": request}
    latest: AgentState = state
    try:
        for chunk in graph.stream(state, config={"recursion_limit": 60}, stream_mode="updates"):
            for node, update in chunk.items():
                if not isinstance(update, dict):
                    continue
                latest = {**latest, **update}
                trace = update.get("trace") or latest.get("trace") or []
                last_event = trace[-1] if trace else {}
                yield {
                    "type": "node",
                    "node": node,
                    "tool": last_event.get("tool"),
                    "status": last_event.get("status"),
                    "summary": last_event.get("summary"),
                    "reason": last_event.get("reason"),
                    "duration_ms": last_event.get("duration_ms"),
                    "plan": update.get("plan"),
                    "charts": update.get("charts"),
                }
                if node == "respond":
                    yield {"type": "result", **{k: v for k, v in _result(latest).items() if k != "tool_results"}}
    except Exception as exc:  # noqa: BLE001 - the stream must always close cleanly
        log.exception("agent stream failed")
        yield {"type": "error", "error": f"{type(exc).__name__}: {exc}"}
        yield {"type": "result", **{k: v for k, v in _result({**latest, "status": "failed", "final_answer": latest.get("final_answer") or f"The analysis failed: {exc}"}).items() if k != "tool_results"}}


def health() -> dict[str, Any]:
    return provider_status()
