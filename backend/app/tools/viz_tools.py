"""Visualization tool: builds real Plotly figures from the actual dataset."""
from __future__ import annotations

import json
import uuid
from typing import Any, Literal

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from pydantic import BaseModel, Field

from ..core.errors import ToolExecutionError
from ..services.dataset_service import load_dataframe
from .registry import ToolContext, register

PALETTE = ["#6366F1", "#8B5CF6", "#2DD4BF", "#FB7185", "#F59E0B", "#38BDF8", "#A78BFA", "#34D399"]
GRID = "rgba(148,163,184,0.14)"
TEXT = "#CBD5E1"


class ChartArgs(BaseModel):
    chart_type: Literal["bar", "line", "area", "scatter", "histogram", "box", "pie", "heatmap"] = Field(
        description="Chart type that honestly fits the data: bar for category comparison, line/area for time trends, scatter for two numeric variables, histogram for distributions, box for spread per category, pie only for parts of a whole with <= 6 categories, heatmap for correlation matrices."
    )
    x: str | None = Field(default=None, description="Column for the x axis (or the category column).")
    y: str | None = Field(default=None, description="Numeric column for the y axis.")
    agg: Literal["sum", "mean", "median", "count", "max", "min"] = "sum"
    group_by: str | None = Field(default=None, description="Optional second categorical column to split series by.")
    top_n: int = Field(default=10, ge=1, le=40)
    time_grain: Literal["D", "W", "M", "Q", "Y"] | None = Field(default=None, description="Aggregate a date column to this grain.")
    bins: int = Field(default=30, ge=5, le=80, description="Histogram bins.")
    title: str | None = None


@register(
    "generate_visualization",
    "Create a Plotly chart from real dataset values and return the figure plus a one-line explanation of what it shows.",
    ChartArgs,
    category="visualization",
)
def generate_visualization(ctx: ToolContext, args: ChartArgs) -> dict[str, Any]:
    df = load_dataframe(ctx.dataset_id or "")
    for col in (args.x, args.y, args.group_by):
        if col and col not in df.columns:
            raise ToolExecutionError(f"Unknown column '{col}'. Available: {', '.join(map(str, df.columns))}")
    fig = go.Figure()
    explanation = ""

    if args.chart_type == "heatmap":
        numeric = df.select_dtypes("number")
        if numeric.shape[1] < 2:
            raise ToolExecutionError("A heatmap needs at least two numeric columns.")
        corr = numeric.corr(numeric_only=True)
        fig.add_trace(go.Heatmap(z=corr.values, x=list(corr.columns), y=list(corr.columns), colorscale="Bluyl", zmin=-1, zmax=1))
        explanation = "Correlation matrix over the numeric columns; values near +1 or -1 mark the strongest linear relationships."

    elif args.chart_type == "histogram":
        col = args.y or args.x
        if not col:
            raise ToolExecutionError("Histogram needs a numeric column in x or y.")
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        fig.add_trace(go.Histogram(x=series, nbinsx=args.bins, marker_color=PALETTE[0], opacity=0.9))
        explanation = f"Distribution of {col} across {len(series):,} values; the shape shows where the mass and the tails sit."

    elif args.chart_type == "box":
        if not args.x:
            raise ToolExecutionError("Box plot needs a category column in x.")
        cat, val = args.x, args.y
        for name in df[cat].astype(str).unique()[: args.top_n]:
            subset = df[df[cat].astype(str) == name]
            values = pd.to_numeric(subset[val], errors="coerce").dropna() if val else None
            if values is None or values.empty:
                continue
            fig.add_trace(go.Box(y=values, name=name, marker_color=PALETTE[len(fig.data) % len(PALETTE)]))
        explanation = f"Spread of {val or 'row counts'} per {cat}: the box is the middle 50%, the line is the median, dots are outliers."

    elif args.chart_type == "pie":
        if not args.x:
            raise ToolExecutionError("Pie chart needs a category column in x.")
        counts = df[args.x].astype(str).value_counts().head(6)
        fig.add_trace(go.Pie(labels=list(counts.index), values=list(counts.values), hole=0.45, marker_colors=PALETTE))
        explanation = f"Share of rows across the top {len(counts)} values of {args.x}."

    elif args.chart_type == "scatter":
        if not args.x or not args.y:
            raise ToolExecutionError("Scatter needs both x and y columns.")
        work = df[[args.x, args.y]].apply(pd.to_numeric, errors="coerce").dropna().head(5000)
        fig.add_trace(go.Scattergl(x=work[args.x], y=work[args.y], mode="markers", marker={"size": 6, "color": PALETTE[2], "opacity": 0.65}))
        explanation = f"Relationship between {args.x} and {args.y} over {len(work):,} points; a clear slope means the two move together."

    elif args.chart_type in ("line", "area"):
        if not args.x:
            raise ToolExecutionError("Line/area charts need a column in x.")
        work = df.copy()
        if args.time_grain:
            work[args.x] = pd.to_datetime(work[args.x], errors="coerce")
            work = work.dropna(subset=[args.x])
            work["_period"] = work[args.x].dt.to_period({"D": "D", "W": "W", "M": "M", "Q": "Q", "Y": "Y"}[args.time_grain]).dt.start_time
            xcol = "_period"
        else:
            xcol = args.x
        if args.y:
            work[args.y] = pd.to_numeric(work[args.y], errors="coerce")
            if args.group_by:
                pivot = work.groupby([xcol, args.group_by])[args.y].agg(args.agg).unstack(fill_value=0).sort_index()
                for i, col in enumerate(pivot.columns[:6]):
                    fig.add_trace(
                        go.Scatter(
                            x=list(pivot.index), y=pivot[col], mode="lines+markers", name=str(col),
                            line={"width": 2.5, "color": PALETTE[i % len(PALETTE)]},
                            fill="tozeroy" if args.chart_type == "area" else None,
                        )
                    )
                explanation = f"{args.agg}({args.y}) over {args.x} split by {args.group_by}."
            else:
                series = work.groupby(xcol)[args.y].agg(args.agg).sort_index()
                fig.add_trace(
                    go.Scatter(
                        x=list(series.index), y=list(series.values), mode="lines+markers",
                        line={"width": 3, "color": PALETTE[0], "shape": "spline"},
                        fill="tozeroy" if args.chart_type == "area" else None,
                        marker={"size": 5},
                    )
                )
                explanation = f"{args.agg}({args.y}) over time ({args.x}); the slope shows the direction of the trend."
        else:
            counts = work.groupby(xcol).size().sort_index()
            fig.add_trace(go.Scatter(x=list(counts.index), y=list(counts.values), mode="lines+markers", line={"width": 3, "color": PALETTE[1]}))
            explanation = f"Row count over {args.x}."

    else:  # bar
        if not args.x:
            raise ToolExecutionError("Bar chart needs a category column in x.")
        if args.y:
            work = df.copy()
            work[args.y] = pd.to_numeric(work[args.y], errors="coerce")
            grouped = work.groupby(args.x, dropna=True)[args.y].agg(args.agg).sort_values(ascending=False).head(args.top_n)
            y_title = f"{args.agg}({args.y})"
        else:
            grouped = df[args.x].astype(str).value_counts().head(args.top_n)
            y_title = "rows"
        labels = [str(i) for i in grouped.index]
        fig.add_trace(
            go.Bar(
                x=labels, y=[float(v) for v in grouped.values],
                marker={"color": [PALETTE[i % len(PALETTE)] for i in range(len(labels))], "line": {"width": 0}},
                text=[_fmt(v) for v in grouped.values], textposition="outside",
            )
        )
        explanation = f"{y_title} by {args.x}, top {len(labels)} categories."

    title = args.title or _default_title(args)
    fig.update_layout(
        title={"text": title, "font": {"size": 17, "color": "#F8FAFC", "family": "Inter, sans-serif"}, "x": 0.02},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, system-ui, sans-serif", "color": TEXT, "size": 12},
        margin={"l": 56, "r": 24, "t": 56, "b": 48},
        colorway=PALETTE,
        hoverlabel={"bgcolor": "#0F172A", "font": {"color": "#E2E8F0"}},
        legend={"bgcolor": "rgba(0,0,0,0)", "orientation": "h", "y": -0.18},
        xaxis={"gridcolor": GRID, "zeroline": False, "tickangle": -25 if args.chart_type == "bar" and len(str(args.x)) > 0 else 0},
        yaxis={"gridcolor": GRID, "zeroline": False},
        transition={"duration": 400},
    )
    # headroom so value labels above bars are never clipped by the plot area
    if args.chart_type == "bar" and len(fig.data) == 1:
        values = [v for v in fig.data[0].y if v is not None]
        if values:
            top = max(values)
            fig.update_yaxes(range=[min(0, min(values) * 1.05), top * 1.16])
    figure = json.loads(pio.to_json(fig))
    chart_id = uuid.uuid4().hex[:12]
    chart = {"id": chart_id, "title": title, "chart_type": args.chart_type, "explanation": explanation, "figure": figure, "tool": "generate_visualization"}
    ctx.chart_sink().append(chart)
    return {
        "chart_id": chart_id,
        "title": title,
        "chart_type": args.chart_type,
        "explanation": explanation,
        "figure": figure,
        "summary": f"Rendered a {args.chart_type} chart: {title}. {explanation}",
    }


def _default_title(args: ChartArgs) -> str:
    if args.chart_type == "heatmap":
        return "Correlation matrix"
    if args.y:
        return f"{args.agg.title()} of {args.y} by {args.x}" if args.x else f"{args.y}"
    return f"Distribution of {args.x}" if args.x else "Chart"


def _fmt(v: float) -> str:
    v = float(v)
    if abs(v) >= 1_000_000:
        return f"{v / 1_000_000:.1f}M"
    if abs(v) >= 1_000:
        return f"{v / 1_000:.1f}k"
    return f"{v:,.2f}" if abs(v) < 100 else f"{v:,.0f}"
