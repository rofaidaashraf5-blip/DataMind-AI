"""Statistical tools: correlations, anomalies, time series, group-by."""
from __future__ import annotations

from typing import Any, Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from ..core.errors import ToolExecutionError
from ..services.dataset_service import load_dataframe
from .dataset_tools import _frame_records, _scalar
from .registry import ToolContext, register

try:  # optional: scikit-learn is used when available, numpy/scipy otherwise
    from sklearn.ensemble import IsolationForest

    SKLEARN_AVAILABLE = True
except Exception:  # noqa: BLE001 - missing native libs must not break the app
    IsolationForest = None  # type: ignore[assignment]
    SKLEARN_AVAILABLE = False


class CorrelationArgs(BaseModel):
    columns: list[str] | None = Field(default=None, description="Numeric columns to correlate. Omit for all numeric columns (max 12).")
    method: Literal["pearson", "spearman", "kendall"] = "pearson"
    top_n: int = Field(default=8, ge=1, le=30)


@register(
    "calculate_correlations",
    "Compute a correlation matrix over numeric columns and return the strongest positive and negative relationships with their coefficients.",
    CorrelationArgs,
    category="analysis",
)
def calculate_correlations(ctx: ToolContext, args: CorrelationArgs) -> dict[str, Any]:
    df = load_dataframe(ctx.dataset_id or "")
    cols = args.columns or [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])][:12]
    cols = [c for c in cols if c in df.columns]
    if len(cols) < 2:
        raise ToolExecutionError("Correlation needs at least two numeric columns.")
    numeric = df[cols].apply(pd.to_numeric, errors="coerce")
    corr = numeric.corr(method=args.method)
    pairs: list[dict[str, Any]] = []
    for i, a in enumerate(cols):
        for b in cols[i + 1 :]:
            value = corr.loc[a, b]
            if pd.isna(value):
                continue
            pairs.append({"column_a": a, "column_b": b, "correlation": round(float(value), 4), "strength": _strength(float(value))})
    pairs.sort(key=lambda p: abs(p["correlation"]), reverse=True)
    matrix = {"columns": cols, "values": [[None if pd.isna(v) else round(float(v), 4) for v in row] for row in corr.values.tolist()]}
    return {
        "method": args.method,
        "matrix": matrix,
        "pairs": pairs[: args.top_n],
        "summary": (
            f"Strongest relationship: {pairs[0]['column_a']} vs {pairs[0]['column_b']} "
            f"({pairs[0]['correlation']:+.3f}, {pairs[0]['strength']})."
            if pairs
            else "No correlation pairs could be computed."
        ),
    }


def _strength(r: float) -> str:
    a = abs(r)
    if a >= 0.8:
        return "very strong"
    if a >= 0.6:
        return "strong"
    if a >= 0.4:
        return "moderate"
    if a >= 0.2:
        return "weak"
    return "negligible"


class AnomalyArgs(BaseModel):
    columns: list[str] | None = Field(default=None, description="Numeric columns to scan. Omit to use all numeric columns.")
    method: Literal["zscore", "iqr", "isolation_forest"] = "zscore"
    threshold: float = Field(default=3.0, ge=1.0, le=10.0, description="Z-score threshold (zscore method only).")
    top_n: int = Field(default=10, ge=1, le=50)


@register(
    "detect_anomalies",
    "Detect outliers/anomalies in numeric columns using z-score, IQR or isolation forest. Returns counts, share of rows and the most extreme records.",
    AnomalyArgs,
    category="analysis",
)
def detect_anomalies(ctx: ToolContext, args: AnomalyArgs) -> dict[str, Any]:
    df = load_dataframe(ctx.dataset_id or "")
    cols = args.columns or [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    cols = [c for c in cols if c in df.columns][:8]
    if not cols:
        raise ToolExecutionError("No numeric columns available for anomaly detection.")
    report: dict[str, Any] = {}
    extreme_records: list[dict[str, Any]] = []
    total_flags = 0
    for c in cols:
        s = pd.to_numeric(df[c], errors="coerce")
        clean = s.dropna()
        if clean.empty:
            continue
        if args.method == "zscore":
            mean, std = float(clean.mean()), float(clean.std(ddof=0) or 0.0)
            if std == 0:
                mask = pd.Series(False, index=df.index)
                scores = pd.Series(0.0, index=df.index)
            else:
                scores = (s - mean) / std
                mask = scores.abs() > args.threshold
        elif args.method == "iqr":
            q1, q3 = float(clean.quantile(0.25)), float(clean.quantile(0.75))
            iqr = q3 - q1
            lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            mask = (s < lo) | (s > hi)
            scores = (s - float(clean.median())) / (iqr or 1.0)
        else:
            if not SKLEARN_AVAILABLE:
                raise ToolExecutionError("Isolation forest requires scikit-learn, which is not available in this environment.")
            X = clean.to_numpy().reshape(-1, 1)
            model = IsolationForest(contamination=min(0.1, max(0.01, 10 / max(len(clean), 1))), random_state=42)
            pred = model.fit_predict(X)
            mask = pd.Series(False, index=df.index)
            mask.loc[clean.index] = pred == -1
            scores = pd.Series(0.0, index=df.index)
            scores.loc[clean.index] = model.score_samples(X)
        count = int(mask.sum())
        total_flags += count
        report[c] = {
            "anomalies": count,
            "share_pct": round(count / max(len(df), 1) * 100, 2),
            "bounds": _bounds(clean, args.method, args.threshold),
            "most_extreme": [
                {"index": int(i), "value": _scalar(s.loc[i])} for i in scores.abs().sort_values(ascending=False).head(3).index if i in df.index
            ],
        }
        for i in scores.abs().sort_values(ascending=False).head(args.top_n).index:
            if bool(mask.loc[i]):
                rec = {str(k): _scalar(v) for k, v in df.loc[i].head(6).items()}
                rec["_column"] = c
                rec["_value"] = _scalar(s.loc[i])
                extreme_records.append(rec)
    biggest = max(report.items(), key=lambda kv: kv[1]["anomalies"]) if report else None
    return {
        "method": args.method,
        "per_column": report,
        "total_flagged_rows": total_flags,
        "example_records": extreme_records[: args.top_n],
        "summary": (
            f"{args.method} flagged {total_flags:,} outlier row(s) across {len(report)} column(s); "
            f"'{biggest[0]}' has the most ({biggest[1]['anomalies']:,}, {biggest[1]['share_pct']}% of rows)."
            if biggest
            else "No anomalies detected."
        ),
    }


def _bounds(clean: pd.Series, method: str, threshold: float) -> dict[str, float]:
    if method == "zscore":
        mean, std = float(clean.mean()), float(clean.std(ddof=0) or 0.0)
        return {"lower": round(mean - threshold * std, 4), "upper": round(mean + threshold * std, 4)}
    q1, q3 = float(clean.quantile(0.25)), float(clean.quantile(0.75))
    iqr = q3 - q1
    return {"lower": round(q1 - 1.5 * iqr, 4), "upper": round(q3 + 1.5 * iqr, 4)}


class TimeSeriesArgs(BaseModel):
    date_column: str = Field(description="Column holding the date/time.")
    value_column: str = Field(description="Numeric column to aggregate over time.")
    freq: Literal["D", "W", "M", "Q", "Y"] = Field(default="M", description="D=day, W=week, M=month, Q=quarter, Y=year.")
    agg: Literal["sum", "mean", "count", "median"] = "sum"
    group_by: str | None = Field(default=None, description="Optional categorical column to split the series by.")


@register(
    "analyze_time_series",
    "Aggregate a numeric column over time, compute growth, trend direction and the strongest period-over-period changes.",
    TimeSeriesArgs,
    category="analysis",
)
def analyze_time_series(ctx: ToolContext, args: TimeSeriesArgs) -> dict[str, Any]:
    df = load_dataframe(ctx.dataset_id or "")
    for c in (args.date_column, args.value_column):
        if c not in df.columns:
            raise ToolExecutionError(f"Unknown column '{c}'.")
    work = df[[args.date_column, args.value_column] + ([args.group_by] if args.group_by and args.group_by in df.columns else [])].copy()
    work[args.date_column] = pd.to_datetime(work[args.date_column], errors="coerce")
    work = work.dropna(subset=[args.date_column])
    work[args.value_column] = pd.to_numeric(work[args.value_column], errors="coerce")
    if work.empty:
        raise ToolExecutionError("No valid dates in the chosen column.")
    rule = {"D": "D", "W": "W", "M": "MS", "Q": "QS", "Y": "YS"}[args.freq]
    grouped = work.set_index(args.date_column).groupby(pd.Grouper(freq=rule))
    if args.group_by and args.group_by in work.columns:
        series = grouped[args.value_column].agg(args.agg).unstack(fill_value=0)
    else:
        series = grouped[args.value_column].agg(args.agg).to_frame(name=args.agg)
    series = series[series.index.notna()]
    first, last = float(series.iloc[:, 0].iloc[0]), float(series.iloc[:, 0].iloc[-1])
    change = ((last - first) / abs(first) * 100) if first else None
    values = series.iloc[:, 0]
    pct = values.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    top_period = str(pct.idxmax())[:10] if not pct.empty else None
    low_period = str(pct.idxmin())[:10] if not pct.empty else None
    direction = "upward" if len(values) > 1 and last > first else ("downward" if len(values) > 1 and last < first else "flat")
    points = [
        {"period": str(idx)[:10], **{str(col): (None if pd.isna(val) else round(float(val), 2)) for col, val in row.items()}}
        for idx, row in series.iterrows()
    ]
    return {
        "freq": args.freq,
        "agg": args.agg,
        "periods": len(series),
        "series": points[:120],
        "first_value": round(first, 2),
        "last_value": round(last, 2),
        "change_pct": None if change is None else round(change, 2),
        "trend": direction,
        "best_period": top_period,
        "worst_period": low_period,
        "summary": (
            f"{args.agg}({args.value_column}) is {direction}: {first:,.2f} in {str(series.index[0])[:10]} to {last:,.2f} in "
            f"{str(series.index[-1])[:10]} ({change:+.1f}% change) across {len(series)} periods."
            if change is not None
            else f"{len(series)} periods computed."
        ),
    }


class GroupByArgs(BaseModel):
    group_column: str = Field(description="Categorical column to group by.")
    value_column: str | None = Field(default=None, description="Numeric column to aggregate. Omit for row counts.")
    agg: Literal["sum", "mean", "median", "count", "max", "min"] = "sum"
    top_n: int = Field(default=10, ge=1, le=50)
    ascending: bool = False


@register(
    "group_by_analysis",
    "Rank the categories of a column by a numeric metric (or by count). Use for 'best performing product', 'top region' style questions.",
    GroupByArgs,
    category="analysis",
)
def group_by_analysis(ctx: ToolContext, args: GroupByArgs) -> dict[str, Any]:
    df = load_dataframe(ctx.dataset_id or "")
    if args.group_column not in df.columns:
        raise ToolExecutionError(f"Unknown column '{args.group_column}'.")
    if args.value_column and args.value_column not in df.columns:
        raise ToolExecutionError(f"Unknown column '{args.value_column}'.")
    if args.value_column:
        work = df[[args.group_column, args.value_column]].copy()
        work[args.value_column] = pd.to_numeric(work[args.value_column], errors="coerce")
        grouped = work.groupby(args.group_column, dropna=True)[args.value_column].agg(args.agg)
        metric = f"{args.agg} of {args.value_column}"
    else:
        grouped = df.groupby(args.group_column, dropna=True).size()
        metric = "row count"
    grouped = grouped.sort_values(ascending=args.ascending)
    total = float(grouped.sum()) if args.value_column else float(grouped.sum())
    top = grouped.head(args.top_n)
    rows = [
        {"group": str(k), "value": round(float(v), 2), "share_pct": round(float(v) / total * 100, 2) if total else 0.0}
        for k, v in top.items()
    ]
    leader = rows[0] if rows else None
    return {
        "group_column": args.group_column,
        "metric": metric,
        "groups": int(len(grouped)),
        "rows": rows,
        "summary": (
            f"{metric} by {args.group_column}: {len(grouped)} groups. Top group is '{leader['group']}' with "
            f"{leader['value']:,.2f} ({leader['share_pct']}% of the total)."
            if leader
            else "No groups found."
        ),
    }
