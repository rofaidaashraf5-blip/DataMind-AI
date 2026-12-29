from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ...core.errors import DataMindError
from ...db import get_db
from ...models import Dataset
from ...services.dataset_service import load_dataframe, profile_dataframe, read_upload, save_dataset
from ..deps import get_session_id

router = APIRouter(prefix="/datasets", tags=["datasets"])


def _to_out(ds: Dataset) -> dict:
    return {
        "id": ds.id,
        "name": ds.name,
        "original_filename": ds.original_filename,
        "rows": ds.rows,
        "columns": ds.columns,
        "size_bytes": ds.size_bytes,
        "is_demo": bool(ds.is_demo),
        "created_at": ds.created_at.isoformat(),
        "quality_score": (ds.profile_json or {}).get("quality", {}).get("score"),
    }


@router.post("/upload")
async def upload_dataset(file: UploadFile = File(...), session_id: str = Depends(get_session_id)) -> dict:
    raw = await file.read()
    try:
        df = read_upload(file.filename or "dataset.csv", raw)
        saved = save_dataset(df, file.filename or "dataset.csv", session_id)
    except DataMindError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return {"dataset": {"id": saved["id"], "rows": saved["rows"], "columns": saved["columns"], "name": file.filename}, "profile": saved["profile"]}


@router.post("/demo")
def load_demo(db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    from ...services.demo_service import ensure_demo_dataset

    result = ensure_demo_dataset(db, session_id)
    return result


@router.get("")
def list_datasets(db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    rows = db.query(Dataset).filter(Dataset.session_id == session_id).order_by(Dataset.created_at.desc()).all()
    return {"datasets": [_to_out(r) for r in rows]}


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    ds = db.get(Dataset, dataset_id)
    if ds is None or ds.session_id != session_id:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return {"dataset": _to_out(ds), "profile": ds.profile_json}


@router.get("/{dataset_id}/profile")
def get_profile(dataset_id: str, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    ds = db.get(Dataset, dataset_id)
    if ds is None or ds.session_id != session_id:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    profile = ds.profile_json or profile_dataframe(load_dataframe(dataset_id))
    return {"profile": profile}


@router.get("/{dataset_id}/preview")
def preview(dataset_id: str, limit: int = 25, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    ds = db.get(Dataset, dataset_id)
    if ds is None or ds.session_id != session_id:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    df = load_dataframe(dataset_id).head(max(1, min(limit, 200)))
    for c in df.columns:
        if str(df[c].dtype).startswith("datetime"):
            df[c] = df[c].astype(str)
    df = df.where(df.notna(), None)
    return {"columns": [str(c) for c in df.columns], "rows": df.to_dict(orient="records"), "total_rows": ds.rows}


@router.delete("/{dataset_id}")
def delete_dataset(dataset_id: str, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    ds = db.get(Dataset, dataset_id)
    if ds is None or ds.session_id != session_id:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    db.delete(ds)
    db.commit()
    return {"deleted": True, "id": dataset_id}
