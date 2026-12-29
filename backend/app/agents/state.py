"""Shared agent state carried through every LangGraph node."""
from __future__ import annotations

from typing import Any, TypedDict


class PlanStep(TypedDict, total=False):
    agent: str      # data_understanding | analysis | visualization | retrieval | report
    tool: str       # registered tool name
    arguments: dict[str, Any]
    reason: str


class TraceEvent(TypedDict, total=False):
    ts: str
    node: str
    tool: str
    status: str
    duration_ms: float
    summary: str
    reason: str
    round: int
    error: str | None


class AgentState(TypedDict, total=False):
    # identity / routing
    session_id: str
    conversation_id: str
    dataset_id: str | None
    request: str
    history: list[dict[str, Any]]
    # understanding
    dataset_profile: dict[str, Any]
    # planning + execution
    analysis_goal: str
    plan: list[PlanStep]
    plan_history: list[PlanStep]
    step_index: int
    rounds: int
    max_rounds: int
    plan_complete: bool
    tool_results: list[dict[str, Any]]
    retrieved: list[dict[str, Any]]
    charts: list[dict[str, Any]]
    tables: list[dict[str, Any]]
    findings: list[dict[str, Any]]
    report_pending: bool
    report_done: bool
    report_step: PlanStep
    limitations: list[str]
    critique: dict[str, Any]
    critique_rounds: int
    # output
    final_answer: str
    followups: list[str]
    status: str
    error: str | None
    trace: list[TraceEvent]
    provider: str
    provider_mode: str
    started_at: float
