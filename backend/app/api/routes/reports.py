from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ...db import get_db
from ...models import Report
from ..deps import get_session_id

router = APIRouter(prefix="/reports", tags=["reports"])

FORMATS = {"html": ("html_path", "text/html"), "pdf": ("pdf_path", "application/pdf"), "md": ("markdown_path", "text/markdown"), "csv": ("csv_path", "text/csv")}


@router.get("")
def list_reports(db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    rows = db.query(Report).filter(Report.session_id == session_id).order_by(Report.created_at.desc()).limit(50).all()
    return {
        "reports": [
            {
                "id": r.id,
                "title": r.title,
                "dataset_id": r.dataset_id,
                "conversation_id": r.conversation_id,
                "created_at": r.created_at.isoformat(),
                "summary": r.summary,
                "formats": [f for f, (attr, _) in FORMATS.items() if getattr(r, attr, None)],
            }
            for r in rows
        ]
    }


@router.get("/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    r = db.get(Report, report_id)
    if r is None or r.session_id != session_id:
        raise HTTPException(status_code=404, detail="Report not found.")
    return {
        "report": {
            "id": r.id,
            "title": r.title,
            "created_at": r.created_at.isoformat(),
            "summary": r.summary,
            "formats": [f for f, (attr, _) in FORMATS.items() if getattr(r, attr, None)],
        }
    }


@router.get("/{report_id}/download")
def download_report(report_id: str, format: str = "html", db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> FileResponse:
    r = db.get(Report, report_id)
    if r is None or r.session_id != session_id:
        raise HTTPException(status_code=404, detail="Report not found.")
    if format not in FORMATS:
        raise HTTPException(status_code=422, detail=f"Unsupported format. Use one of {', '.join(FORMATS)}.")
    attr, media = FORMATS[format]
    path = getattr(r, attr, None)
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail=f"This report has no {format} file.")
    filename = f"{r.title.replace(' ', '_')[:60]}.{format}"
    return FileResponse(path, media_type=media, filename=filename)


@router.delete("/{report_id}")
def delete_report(report_id: str, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    r = db.get(Report, report_id)
    if r is None or r.session_id != session_id:
        raise HTTPException(status_code=404, detail="Report not found.")
    db.delete(r)
    db.commit()
    return {"deleted": True}
