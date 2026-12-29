"""Dataset ingestion, validation, caching and profiling.

Every analytical tool reads its data through :func:`load_dataframe`, so a tool
can only ever touch the dataset id the agent was given for the current session.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..core.config import get_settings
from ..core.errors import NotFoundError, ValidationError
from ..core.logging import get_logger

log = get_logger(__name__)
settings = get_settings()

MAX_PROFILE_CATEGORIES = 12
DATE_NAME_HINTS = ("date", "day", "month", "year", "time", "created", "timestamp", "period", "تاريخ")
TARGET_NAME_HINTS = ("target", "label", "outcome", "churn", "converted", "revenue", "sales", "profit", "class", "y")


@dataclass
class DatasetHandle:
    dataset_id: str
    path: Path
    rows: int
    columns: list[str]


def dataset_dir(dataset_id: str) -> Path:
    return settings.data_dir / "datasets" / dataset_id


def canonical_csv(dataset_id: str) -> Path:
    return dataset_dir(dataset_id) / "data.csv"


def _clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    # drop fully empty rows/cols
    df = df.dropna(axis=0, how="all").dropna(axis=1, how="all")
    # de-duplicate column names
    seen: dict[str, int] = {}
    cols = []
    for c in df.columns:
        if c in seen:
            seen[c] += 1
            cols.append(f"{c}_{seen[c]}")
        else:
            seen[c] = 0
            cols.append(c)
    df.columns = cols
    # try to parse object columns that are overwhelmingly numeric or date-like
    for c in df.columns:
        s = df[c]
        if s.dtype == object:
            sample = s.dropna().astype(str).head(200)
            if sample.empty:
                continue
            numeric = pd.to_numeric(sample.str.replace(",", "", regex=False), errors="coerce")
            if numeric.notna().mean() > 0.95:
                df[c] = pd.to_numeric(s.astype(str).str.replace(",", "", regex=False), errors="coerce")
                continue
            if _looks_like_dates(sample):
                parsed = pd.to_datetime(df[c], errors="coerce", format="mixed")
                if parsed.notna().mean() > 0.8:
                    df[c] = parsed
    return df.reset_index(drop=True)


def _looks_like_dates(sample: pd.Series) -> bool:
    try:
        parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    except (ValueError, TypeError):
        return False
    return bool(parsed.notna().mean() > 0.8)


def read_upload(filename: str, raw: bytes) -> pd.DataFrame:
    ext = Path(filename).suffix.lower()
    if ext not in settings.allowed_extensions:
        raise ValidationError(f"Unsupported file type '{ext}'. Allowed: {', '.join(settings.allowed_extensions)}")
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise ValidationError(f"File is larger than the {settings.max_upload_mb} MB limit.")
    if not raw:
        raise ValidationError("The uploaded file is empty.")
    try:
        if ext == ".csv":
            df = _read_csv(raw)
        elif ext in (".xlsx", ".xls"):
            df = pd.read_excel(io.BytesIO(raw))
        elif ext == ".json":
            df = _read_json(raw)
        else:  # pragma: no cover - guarded above
            raise ValidationError(f"Unsupported file type '{ext}'.")
    except ValidationError:
        raise
    except Exception as exc:  # noqa: BLE001 - surfaced to the user
        raise ValidationError(f"Could not parse '{filename}': {exc}") from exc
    if df.empty:
        raise ValidationError("The file parsed but contains no rows.")
    if len(df) > settings.max_rows:
        raise ValidationError(f"Dataset has {len(df):,} rows; the limit is {settings.max_rows:,}.")
    return _clean_frame(df)


def _read_csv(raw: bytes) -> pd.DataFrame:
    last: Exception | None = None
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(raw), encoding=enc, sep=None, engine="python")
        except UnicodeDecodeError as exc:
            last = exc
        except Exception as exc:  # noqa: BLE001
            last = exc
            break
    raise ValidationError(f"CSV could not be parsed: {last}")


def _read_json(raw: bytes) -> pd.DataFrame:
    payload = json.loads(raw.decode("utf-8", errors="replace"))
    if isinstance(payload, dict):
        for value in payload.values():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                return pd.DataFrame(value)
        return pd.json_normalize(payload)
    if isinstance(payload, list):
        return pd.json_normalize(payload)
    raise ValidationError("JSON must be a list of records or an object containing one.")


def save_dataset(df: pd.DataFrame, filename: str, session_id: str, *, name: str | None = None, is_demo: bool = False) -> dict[str, Any]:
    from ..db import SessionLocal
    from ..models import Dataset

    dataset_id = hashlib.sha1(f"{session_id}:{filename}:{datetime.now(timezone.utc).isoformat()}".encode()).hexdigest()[:32]
    ddir = dataset_dir(dataset_id)
    ddir.mkdir(parents=True, exist_ok=True)
    csv_path = ddir / "data.csv"
    df.to_csv(csv_path, index=False)
    profile = profile_dataframe(df)
    (ddir / "profile.json").write_text(json.dumps(profile, indent=2, default=str), encoding="utf-8")

    with SessionLocal() as db:
        row = Dataset(
            id=dataset_id,
            session_id=session_id,
            name=name or Path(filename).stem.replace("_", " ").title(),
            original_filename=filename,
            stored_path=str(csv_path),
            rows=int(len(df)),
            columns=int(df.shape[1]),
            size_bytes=int(csv_path.stat().st_size),
            is_demo=int(is_demo),
            profile_json=profile,
        )
        db.add(row)
        db.commit()
    return {"id": dataset_id, "rows": int(len(df)), "columns": int(df.shape[1]), "profile": profile}


@lru_cache(maxsize=8)
def _load_cached(path: str, mtime: float) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=True, low_memory=False)
    for c in df.columns:
        if df[c].dtype == object:
            parsed = pd.to_datetime(df[c], errors="coerce", format="mixed")
            if parsed.notna().mean() > 0.9:
                df[c] = parsed
    return df


def load_dataframe(dataset_id: str) -> pd.DataFrame:
    path = canonical_csv(dataset_id)
    if not path.exists():
        raise NotFoundError(f"Dataset '{dataset_id}' was not found.")
    return _load_cached(str(path), path.stat().st_mtime).copy()


def get_dataset_row(dataset_id: str, session_id: str):
    from ..db import SessionLocal
    from ..models import Dataset

    with SessionLocal() as db:
        row = db.get(Dataset, dataset_id)
        if row is None or row.session_id != session_id:
            raise NotFoundError(f"Dataset '{dataset_id}' was not found.")
        db.expunge(row)
        return row


def profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    n = int(len(df))
    columns: list[dict[str, Any]] = []
    for c in df.columns:
        s = df[c]
        missing = int(s.isna().sum())
        nunique = int(s.nunique(dropna=True))
        kind = _column_kind(s)
        info: dict[str, Any] = {
            "name": str(c),
            "dtype": str(s.dtype),
            "kind": kind,
            "missing": missing,
            "missing_pct": round(missing / n * 100, 2) if n else 0.0,
            "unique": nunique,
            "unique_pct": round(nunique / n * 100, 2) if n else 0.0,
            "sample": [_jsonable(v) for v in s.dropna().head(3).tolist()],
        }
        if kind == "numeric":
            clean = pd.to_numeric(s, errors="coerce").dropna()
            if not clean.empty:
                info["stats"] = {
                    "mean": float(clean.mean()),
                    "median": float(clean.median()),
                    "std": float(clean.std(ddof=0) or 0.0),
                    "min": float(clean.min()),
                    "max": float(clean.max()),
                    "q25": float(clean.quantile(0.25)),
                    "q75": float(clean.quantile(0.75)),
                }
                info["outliers_iqr"] = int(_iqr_outlier_count(clean))
        elif kind in ("categorical", "boolean"):
            vc = s.astype(str).value_counts().head(MAX_PROFILE_CATEGORIES)
            info["top_values"] = [{"value": str(k), "count": int(v)} for k, v in vc.items()]
        elif kind == "datetime":
            clean = pd.to_datetime(s, errors="coerce").dropna()
            if not clean.empty:
                info["range"] = {"min": clean.min().isoformat(), "max": clean.max().isoformat()}
        columns.append(info)

    duplicates = int(df.duplicated().sum())
    total_cells = max(n * df.shape[1], 1)
    missing_cells = int(df.isna().sum().sum())
    date_columns = [c["name"] for c in columns if c["kind"] == "datetime"]
    numeric_columns = [c["name"] for c in columns if c["kind"] == "numeric"]
    categorical_columns = [c["name"] for c in columns if c["kind"] in ("categorical", "boolean")]

    quality = _quality_report(columns, duplicates, n, missing_cells, total_cells)
    return {
        "rows": n,
        "columns": int(df.shape[1]),
        "column_names": [str(c) for c in df.columns],
        "column_profiles": columns,
        "numeric_columns": numeric_columns,
        "categorical_columns": categorical_columns,
        "datetime_columns": date_columns,
        "duplicate_rows": duplicates,
        "missing_cells": missing_cells,
        "missing_pct": round(missing_cells / total_cells * 100, 2),
        "detected_date_column": _pick_date_column(date_columns, df),
        "candidate_targets": _pick_targets(numeric_columns, categorical_columns, df),
        "quality": quality,
        "memory_kb": round(float(df.memory_usage(deep=True).sum()) / 1024, 1),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def _column_kind(s: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"
    if pd.api.types.is_numeric_dtype(s):
        return "numeric"
    nunique = s.nunique(dropna=True)
    if nunique <= max(20, int(len(s) * 0.05)):
        return "categorical"
    return "text"


def _iqr_outlier_count(clean: pd.Series) -> int:
    q1, q3 = clean.quantile(0.25), clean.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return 0
    return int(((clean < q1 - 1.5 * iqr) | (clean > q3 + 1.5 * iqr)).sum())


def _quality_report(columns: list[dict[str, Any]], duplicates: int, n: int, missing_cells: int, total_cells: int) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    if duplicates:
        issues.append({"severity": "warning", "message": f"{duplicates:,} duplicate rows ({duplicates / max(n, 1) * 100:.1f}% of the data)."})
    heavy_missing = [c["name"] for c in columns if c["missing_pct"] > 40]
    for name in heavy_missing:
        issues.append({"severity": "warning", "message": f"Column '{name}' is missing in more than 40% of rows."})
    constant = [c["name"] for c in columns if c["unique"] <= 1]
    for name in constant:
        issues.append({"severity": "info", "message": f"Column '{name}' has a single distinct value."})
    high_card = [c["name"] for c in columns if c["kind"] == "text" and c["unique_pct"] > 80]
    for name in high_card[:3]:
        issues.append({"severity": "info", "message": f"Column '{name}' looks like an identifier (high cardinality)."})
    completeness = 100 - (missing_cells / total_cells * 100)
    uniqueness = 100 - (duplicates / max(n, 1) * 100)
    score = round(max(0.0, min(100.0, 0.6 * completeness + 0.4 * uniqueness)), 1)
    return {"score": score, "completeness_pct": round(completeness, 2), "uniqueness_pct": round(uniqueness, 2), "issues": issues}


def _pick_date_column(date_columns: list[str], df: pd.DataFrame) -> str | None:
    if not date_columns:
        return None
    for c in date_columns:
        if any(h in c.lower() for h in DATE_NAME_HINTS):
            return c
    return date_columns[0]


def _pick_targets(numeric: list[str], categorical: list[str], df: pd.DataFrame) -> list[str]:
    picks: list[str] = []
    for c in numeric + categorical:
        if any(h == c.lower().strip() or c.lower().strip().endswith(h) for h in TARGET_NAME_HINTS):
            picks.append(c)
    if not picks and numeric:
        picks.append(numeric[-1])
    return picks[:3]


def _jsonable(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        f = float(value)
        return None if math.isnan(f) else f
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def sanitize_identifier(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]", "_", name)


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'
