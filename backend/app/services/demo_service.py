"""Loads the bundled synthetic demo dataset for a session (idempotent)."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from ..models import Dataset
from ..rag.vector_store import ingest_document
from ..services.dataset_service import read_upload, save_dataset

DEMO_DIR = Path(__file__).resolve().parents[2] / "demo"
DEMO_CSV = DEMO_DIR / "sales_performance_demo.csv"
DEMO_DOC = DEMO_DIR / "data_dictionary.md"


def ensure_demo_dataset(db: Session, session_id: str) -> dict:
    existing = (
        db.query(Dataset)
        .filter(Dataset.session_id == session_id, Dataset.is_demo == 1)
        .order_by(Dataset.created_at.desc())
        .first()
    )
    if existing is not None:
        return {
            "dataset": {
                "id": existing.id,
                "name": existing.name,
                "rows": existing.rows,
                "columns": existing.columns,
                "is_demo": True,
            },
            "profile": existing.profile_json,
            "created": False,
        }

    raw = DEMO_CSV.read_bytes()
    df = read_upload(DEMO_CSV.name, raw)
    saved = save_dataset(df, DEMO_CSV.name, session_id, name="Sales Performance (demo)", is_demo=True)
    if DEMO_DOC.exists():
        ingest_document(
            session_id=session_id,
            filename="data_dictionary.md",
            text=DEMO_DOC.read_text(encoding="utf-8"),
            dataset_id=saved["id"],
            kind="data_dictionary",
        )
    return {
        "dataset": {"id": saved["id"], "name": "Sales Performance (demo)", "rows": saved["rows"], "columns": saved["columns"], "is_demo": True},
        "profile": saved["profile"],
        "created": True,
    }
