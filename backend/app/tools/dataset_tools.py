"""Dataset-facing tools: inspection, column statistics, SQL."""
from __future__ import annotations

from typing import Any, Literal

import duckdb
import pandas as pd
from pydantic import BaseModel, Field

from ..core.errors import ToolExecutionError
from ..services.dataset_service import load_dataframe, profile_dataframe
from .registry import ToolContext, register

MAX_ROWS_RETURNED = 200


class InspectArgs(BaseModel):
    include_sample: bool = Field(default=True, description="Include a 5-row sample of the dataset.")


@register(
    "inspect_dataset",
    "Profile the dataset: column names, data types, missing values, duplicates, candidate date/target columns and a data-quality score. Call this first when you do not already have the dataset profile.",
    InspectArgs,
    category="understanding",
)
def inspect_dataset(ctx: ToolContext, args: InspectArgs) -> dict[str, Any]:
    if not ctx.dataset_id:
        raise ToolExecutionError("No dataset is attached to this conversation.")
    df = load_dataframe(ctx.dataset_id)
    profile = profile_dataframe(df)
    out: dict[str, Any] = {"profile": profile}
    if args.include_sample:
        out["sample"] = _frame_records(df.head(5))
    out["summary"] = (
        f"Dataset has {profile['rows']:,} rows and {profile['columns']} columns "
        f"({len(profile['numeric_columns'])} numeric, {len(profile['categorical_columns'])} categorical, "
        f"{len(profile['datetime_columns'])} date). {profile['duplicate_rows']:,} duplicate rows, "
        f"{profile['missing_pct']}% missing cells, quality score {profile['quality']['score']}/100."
    )
    return out


class ColumnStatsArgs(BaseModel):
    columns: list[str] | None = Field(default=None, description="Columns to summarise. Omit for all columns.")
    include_distribution: bool = Field(default=True, description="Include a value distribution for categorical columns.")


@register(
    "get_column_statistics",
    "Descriptive statistics for one or more columns: mean/median/std/min/max/quartiles, skew, missing share, and top categories.",
    ColumnStatsArgs,
    category="analysis",
)
def get_column_statistics(ctx: ToolContext, args: ColumnStatsArgs) -> dict[str, Any]:
    df = load_dataframe(ctx.dataset_id or "")
    cols = args.columns or list(df.columns)
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ToolExecutionError(f"Unknown columns: {', '.join(missing)}. Available: {', '.join(map(str, df.columns))}")
    stats: dict[str, Any] = {}
    for c in cols:
        s = df[c]
        entry: dict[str, Any] = {
            "dtype": str(s.dtype),
            "count": int(s.notna().sum()),
            "missing": int(s.isna().sum()),
            "missing_pct": round(float(s.isna().mean() * 100), 2),
            "unique": int(s.nunique(dropna=True)),
        }
        if pd.api.types.is_numeric_dtype(s):
            clean = pd.to_numeric(s, errors="coerce").dropna()
            if not clean.empty:
                entry.update(
                    {
                        "mean": round(float(clean.mean()), 4),
                        "median": round(float(clean.median()), 4),
                        "std": round(float(clean.std(ddof=0) or 0.0), 4),
                        "min": round(float(clean.min()), 4),
                        "max": round(float(clean.max()), 4),
                        "q25": round(float(clean.quantile(0.25)), 4),
                        "q75": round(float(clean.quantile(0.75)), 4),
                        "skew": round(float(clean.skew() or 0.0), 4),
                        "zeros": int((clean == 0).sum()),
                        "negatives": int((clean < 0).sum()),
                    }
                )
        elif pd.api.types.is_datetime64_any_dtype(s):
            clean = s.dropna()
            if not clean.empty:
                entry.update({"min": clean.min().isoformat(), "max": clean.max().isoformat(), "range_days": int((clean.max() - clean.min()).days)})
        else:
            vc = s.astype(str).value_counts().head(10)
            entry["top_values"] = [{"value": str(k), "count": int(v), "share_pct": round(float(v / max(len(s), 1) * 100), 2)} for k, v in vc.items()]
            if args.include_distribution:
                entry["distribution"] = entry["top_values"]
        stats[str(c)] = entry
    return {"statistics": stats, "summary": f"Computed statistics for {len(stats)} column(s)."}


class QueryArgs(BaseModel):
    sql: str = Field(description="A DuckDB SELECT statement. The dataset is available as the table `dataset`. Quote column names with double quotes when they contain spaces.")
    limit: int = Field(default=50, ge=1, le=MAX_ROWS_RETURNED)


@register(
    "query_dataset",
    "Run a read-only SQL query (DuckDB dialect) against the dataset table named `dataset`. Use it for group-bys, filters, joins over columns, ranking and custom metrics.",
    QueryArgs,
    category="analysis",
)
def query_dataset(ctx: ToolContext, args: QueryArgs) -> dict[str, Any]:
    df = load_dataframe(ctx.dataset_id or "")
    sql = args.sql.strip().rstrip(";")
    lowered = sql.lower()
    for banned in ("insert ", "update ", "delete ", "drop ", "create ", "attach ", "copy ", "pragma", "read_csv", "read_parquet", "install ", "load "):
        if banned in lowered:
            raise ToolExecutionError(f"Statement contains a forbidden keyword: {banned.strip()}")
    if not (lowered.startswith("select") or lowered.startswith("with")):
        raise ToolExecutionError("Only SELECT / WITH queries are allowed.")
    con = duckdb.connect(database=":memory:")
    try:
        con.register("dataset", df)
        result = con.execute(sql).fetchdf()
    except Exception as exc:  # noqa: BLE001
        raise ToolExecutionError(f"SQL error: {exc}") from exc
    finally:
        con.close()
    limited = result.head(args.limit)
    rows = _frame_records(limited)
    ctx.table_sink().append({"title": "SQL result", "columns": [str(c) for c in limited.columns], "rows": rows[:50], "total_rows": int(len(result))})
    return {
        "columns": [str(c) for c in limited.columns],
        "rows": rows,
        "row_count": int(len(result)),
        "truncated": bool(len(result) > args.limit),
        "summary": f"Query returned {len(result):,} row(s); showing {len(limited)}. Columns: {', '.join(map(str, limited.columns))}.",
    }


def _frame_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    safe = df.copy()
    for c in safe.columns:
        if pd.api.types.is_datetime64_any_dtype(safe[c]):
            safe[c] = safe[c].astype(str)
    safe = safe.where(pd.notna(safe), None)
    return [{str(k): _scalar(v) for k, v in rec.items()} for rec in safe.to_dict(orient="records")]


def _scalar(v: Any) -> Any:
    if isinstance(v, (pd.Timestamp,)):
        return v.isoformat()
    try:
        import numpy as np

        if isinstance(v, np.integer):
            return int(v)
        if isinstance(v, np.floating):
            return float(v)
        if isinstance(v, np.bool_):
            return bool(v)
    except Exception:  # noqa: BLE001
        pass
    return v
