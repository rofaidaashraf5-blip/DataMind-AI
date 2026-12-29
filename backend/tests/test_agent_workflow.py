"""The agent must route, call real tools, and ground its answer in tool output."""
from __future__ import annotations

import pytest

from app.agents.local_planner import LocalPlanner
from app.agents.runner import run_agent
from app.services.dataset_service import load_dataframe, profile_dataframe

SESSION = "testsession0001"


@pytest.fixture(scope="module")
def profile(dataset_id):
    return profile_dataframe(load_dataframe(dataset_id))


def _tools_for(request: str, profile: dict) -> list[str]:
    plan = LocalPlanner().plan(request=request, profile=profile, results=[], history=[])
    return [s["tool"] for s in plan["steps"]]


def test_routing_ranking_question(profile):
    tools = _tools_for("Which products perform best by revenue?", profile)
    assert "inspect_dataset" in tools
    assert "group_by_analysis" in tools
    assert "generate_visualization" in tools


def test_routing_trend_question(profile):
    tools = _tools_for("How did revenue trend over time?", profile)
    assert "analyze_time_series" in tools


def test_routing_anomaly_question(profile):
    tools = _tools_for("Are there unusual orders or outliers?", profile)
    assert "detect_anomalies" in tools


def test_routing_correlation_question(profile):
    tools = _tools_for("Is there a relationship between discount and revenue?", profile)
    assert "calculate_correlations" in tools


def test_routing_report_request(profile):
    tools = _tools_for("Analyze revenue by category and generate a report", profile)
    assert "generate_report" in tools


def test_no_dataset_returns_no_tool_steps():
    plan = LocalPlanner().plan(request="hello", profile={}, results=[], history=[])
    assert plan["steps"] == []


def test_full_graph_run_uses_real_tools(dataset_id):
    result = run_agent(
        session_id=SESSION,
        conversation_id="conv-test-1",
        dataset_id=dataset_id,
        request="Analyze business performance: best products, revenue trend, unusual orders.",
        history=[],
        profile={},
    )
    tools_used = [t["tool"] for t in result["tool_calls"]]
    assert "inspect_dataset" in tools_used
    assert "group_by_analysis" in tools_used
    assert "analyze_time_series" in tools_used
    assert "detect_anomalies" in tools_used
    assert all(t["status"] == "ok" for t in result["tool_calls"]), result["tool_calls"]
    assert len(result["charts"]) >= 2
    assert result["answer"].strip()
    assert result["status"] == "completed"
    # every number in the findings must be traceable to a real tool output
    assert result["critique"]["supported"] is True, result["critique"]
    df = load_dataframe(dataset_id)
    top_revenue = float(df.groupby("product")["revenue"].sum().max())
    group_output = next(t for t in result["tool_results"] if t["tool"] == "group_by_analysis")["output"]
    assert abs(group_output["rows"][0]["value"] - round(top_revenue, 2)) < 0.01
    assert any(f"{top_revenue:,.2f}" in f.get("detail", "") for f in result["findings"])


def test_agent_trace_records_nodes_and_durations(dataset_id):
    result = run_agent(
        session_id=SESSION,
        conversation_id="conv-test-2",
        dataset_id=dataset_id,
        request="Which region has the highest revenue?",
        history=[],
        profile={},
    )
    nodes = [e["node"] for e in result["trace"]]
    assert "supervisor" in nodes
    assert "insight" in nodes
    assert "critic" in nodes
    assert "respond" in nodes
    assert all(e.get("duration_ms") is not None for e in result["trace"] if e.get("tool") not in ("plan", "final_answer"))


def test_follow_up_question_uses_conversation_history(dataset_id):
    history = [
        {"role": "user", "content": "Which product performs best?"},
        {"role": "assistant", "content": "Pulse Wireless Earbuds leads on revenue."},
    ]
    result = run_agent(
        session_id=SESSION,
        conversation_id="conv-test-3",
        dataset_id=dataset_id,
        request="And how does that change by region?",
        history=history,
        profile={},
    )
    assert result["status"] == "completed"
    assert result["answer"].strip()
    assert result["tool_calls"]


def test_tool_failure_is_handled_without_crashing(dataset_id, monkeypatch):
    from app.agents.local_planner import LocalPlanner as LP

    original = LP.plan

    def broken_plan(self, *, request, profile, results, history):
        return {
            "analysis_goal": "deliberately broken step",
            "steps": [
                {"agent": "analysis", "tool": "get_column_statistics", "arguments": {"columns": ["column_that_does_not_exist"]}, "reason": "test"},
                {"agent": "analysis", "tool": "group_by_analysis", "arguments": {"group_column": "product", "value_column": "revenue"}, "reason": "recover"},
            ],
        }

    monkeypatch.setattr(LP, "plan", broken_plan)
    result = run_agent(
        session_id=SESSION,
        conversation_id="conv-test-4",
        dataset_id=dataset_id,
        request="Break something",
        history=[],
        profile={},
    )
    monkeypatch.setattr(LP, "plan", original)
    statuses = {t["tool"]: t["status"] for t in result["tool_calls"]}
    assert statuses["get_column_statistics"] == "error"
    assert statuses["group_by_analysis"] == "ok"
    assert result["status"] == "completed"
    assert any("failed" in lim.lower() for lim in result["limitations"])


def test_critic_flags_fabricated_numbers():
    findings = [{"kind": "finding", "title": "Fake", "detail": "Revenue reached 999999.99 in Q3.", "evidence_tool": "group_by_analysis"}]
    results = [{"tool": "group_by_analysis", "status": "ok", "output": {"rows": [{"group": "A", "value": 12.5, "share_pct": 100.0}]}}]
    critique = LocalPlanner().critique(request="test", findings=findings, results=results)
    assert critique["supported"] is False
    assert critique["issues"]


def test_critic_accepts_grounded_findings():
    findings = [{"kind": "finding", "title": "Grounded", "detail": "Group A holds 12.5.", "evidence_tool": "group_by_analysis"}]
    results = [{"tool": "group_by_analysis", "status": "ok", "output": {"rows": [{"group": "A", "value": 12.5, "share_pct": 100.0}]}}]
    critique = LocalPlanner().critique(request="test", findings=findings, results=results)
    assert critique["supported"] is True
