"""Tools must execute against the real dataset and return real numbers."""
from __future__ import annotations

import pytest

from app.tools import TOOLS, ToolContext, execute_tool


@pytest.fixture(scope="module")
def ctx(dataset_id):
    return ToolContext(session_id="testsession0001", dataset_id=dataset_id, conversation_id=None)


def test_registry_exposes_the_required_tools():
    required = {
        "inspect_dataset",
        "get_column_statistics",
        "query_dataset",
        "execute_safe_python_analysis",
        "calculate_correlations",
        "detect_anomalies",
        "analyze_time_series",
        "generate_visualization",
        "retrieve_documents",
        "generate_report",
    }
    assert required.issubset(set(TOOLS))


def test_inspect_dataset(ctx):
    res = execute_tool("inspect_dataset", {}, ctx)
    assert res["status"] == "ok", res
    assert res["output"]["profile"]["rows"] > 1000
    assert "revenue" in res["output"]["profile"]["numeric_columns"]


def test_column_statistics(ctx):
    res = execute_tool("get_column_statistics", {"columns": ["revenue"]}, ctx)
    assert res["status"] == "ok"
    stats = res["output"]["statistics"]["revenue"]
    assert stats["mean"] > 0
    assert stats["max"] >= stats["min"]


def test_sql_query_returns_real_rows(ctx):
    res = execute_tool("query_dataset", {"sql": 'SELECT region, SUM(revenue) AS total FROM dataset GROUP BY region ORDER BY total DESC', "limit": 5}, ctx)
    assert res["status"] == "ok", res
    assert res["output"]["row_count"] >= 5
    assert res["output"]["rows"][0]["total"] > 0


def test_sql_injection_is_blocked(ctx):
    res = execute_tool("query_dataset", {"sql": "DROP TABLE dataset"}, ctx)
    assert res["status"] == "error"
    assert "forbidden" in res["error"].lower()


def test_group_by_analysis(ctx):
    res = execute_tool("group_by_analysis", {"group_column": "product", "value_column": "revenue", "agg": "sum"}, ctx)
    assert res["status"] == "ok"
    rows = res["output"]["rows"]
    assert len(rows) == 10
    assert rows[0]["value"] >= rows[-1]["value"]


def test_correlations(ctx):
    res = execute_tool("calculate_correlations", {"columns": ["units", "unit_price", "revenue", "discount_pct"]}, ctx)
    assert res["status"] == "ok"
    pairs = res["output"]["pairs"]
    assert pairs and abs(pairs[0]["correlation"]) <= 1


def test_anomalies_find_the_planted_bulk_orders(ctx):
    res = execute_tool("detect_anomalies", {"columns": ["units"], "method": "zscore", "threshold": 3.0}, ctx)
    assert res["status"] == "ok"
    assert res["output"]["per_column"]["units"]["anomalies"] >= 1


def test_time_series(ctx):
    res = execute_tool("analyze_time_series", {"date_column": "order_date", "value_column": "revenue", "freq": "M", "agg": "sum"}, ctx)
    assert res["status"] == "ok"
    assert res["output"]["periods"] == 12
    assert res["output"]["trend"] in ("upward", "downward", "flat")


def test_visualization_produces_a_real_plotly_figure(ctx):
    res = execute_tool("generate_visualization", {"chart_type": "bar", "x": "category", "y": "revenue", "agg": "sum"}, ctx)
    assert res["status"] == "ok", res
    fig = res["output"]["figure"]
    assert fig["data"][0]["type"] == "bar"
    assert len(fig["data"][0]["x"]) >= 3
    assert fig["layout"]["title"]["text"]


def test_visualization_rejects_unknown_column(ctx):
    res = execute_tool("generate_visualization", {"chart_type": "bar", "x": "does_not_exist"}, ctx)
    assert res["status"] == "error"
    assert "Unknown column" in res["error"]


def test_python_sandbox_computes(ctx):
    code = "result = {'rows': len(df), 'total_revenue': round(float(df['revenue'].sum()), 2)}"
    res = execute_tool("execute_safe_python_analysis", {"code": code, "purpose": "total revenue"}, ctx)
    assert res["status"] == "ok", res
    assert res["output"]["result"]["rows"] > 1000
    assert res["output"]["result"]["total_revenue"] > 0


def test_python_sandbox_blocks_dangerous_code(ctx):
    for code in ("import os\nresult = os.listdir('/')", "result = open('/etc/passwd').read()"):
        res = execute_tool("execute_safe_python_analysis", {"code": code}, ctx)
        assert res["status"] == "error"


def test_python_sandbox_surfaces_errors(ctx):
    res = execute_tool("execute_safe_python_analysis", {"code": "result = 1/0"}, ctx)
    assert res["status"] == "error"
    assert "ZeroDivisionError" in res["error"]


def test_unknown_tool_is_reported_not_raised(ctx):
    res = execute_tool("not_a_tool", {}, ctx)
    assert res["status"] == "error"
    assert "Unknown tool" in res["error"]


def test_invalid_arguments_are_validated(ctx):
    res = execute_tool("detect_anomalies", {"method": "not_a_method"}, ctx)
    assert res["status"] == "error"
    assert "Invalid arguments" in res["error"]
