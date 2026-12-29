"""The LangGraph StateGraph that orchestrates the analysis."""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from .nodes import (
    analysis_node,
    data_understanding_node,
    make_critic_node,
    make_plan_node,
    make_synthesis_node,
    report_node,
    report_stage_node,
    respond_node,
    retrieval_node,
    route_after_critic,
    route_from_supervisor,
    route_next_step,
    visualization_node,
)
from .providers import LLMProvider
from .state import AgentState

SPECIALISTS = {
    "data_understanding": data_understanding_node,
    "analysis": analysis_node,
    "visualization": visualization_node,
    "retrieval": retrieval_node,
    "report": report_node,
}

ROUTES = {
    "data_understanding": "data_understanding",
    "analysis": "analysis",
    "visualization": "visualization",
    "retrieval": "retrieval",
    "report": "report",
    "synthesis": "synthesis",
    "respond": "respond",
    "supervisor": "supervisor",
}


def build_graph(provider: LLMProvider):
    graph = StateGraph(AgentState)

    graph.add_node("supervisor", make_plan_node(provider))
    for name, fn in SPECIALISTS.items():
        graph.add_node(name, fn)
    graph.add_node("synthesis", make_synthesis_node(provider))
    graph.add_node("report_stage", report_stage_node)
    graph.add_node("critic", make_critic_node(provider))
    graph.add_node("respond", respond_node)

    graph.set_entry_point("supervisor")
    graph.add_conditional_edges("supervisor", route_from_supervisor, ROUTES)
    for name in SPECIALISTS:
        graph.add_conditional_edges(name, route_next_step, ROUTES)
    graph.add_edge("synthesis", "critic")
    graph.add_conditional_edges("critic", route_after_critic, {"supervisor": "supervisor", "report_stage": "report_stage", "respond": "respond"})
    graph.add_edge("report_stage", "respond")
    graph.add_edge("respond", END)
    return graph.compile()
