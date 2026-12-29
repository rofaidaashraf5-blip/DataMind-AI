from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ...db import get_db
from ...models import KnowledgeDocument
from ...rag.vector_store import ingest_document
from ..deps import get_session_id

router = APIRouter(prefix="/documents", tags=["documents"])

TEXT_TYPES = (".md", ".txt", ".csv", ".json", ".yaml", ".yml")
MAX_CHARS = 400_000


@router.post("/upload")
async def upload_document(file: UploadFile = File(...), dataset_id: str | None = None, session_id: str = Depends(get_session_id)) -> dict:
    name = (file.filename or "document.txt").lower()
    if not name.endswith(TEXT_TYPES):
        raise HTTPException(status_code=422, detail=f"Unsupported document type. Allowed: {', '.join(TEXT_TYPES)}")
    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(status_code=422, detail="Document is larger than 2 MB.")
    try:
        text = raw.decode("utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"Could not decode document: {exc}") from exc
    if not text.strip():
        raise HTTPException(status_code=422, detail="Document is empty.")
    result = ingest_document(session_id=session_id, filename=file.filename or "document.txt", text=text[:MAX_CHARS], dataset_id=dataset_id)
    return {"document": result, "filename": file.filename}


@router.get("")
def list_documents(db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    docs = db.query(KnowledgeDocument).filter(KnowledgeDocument.session_id == session_id).order_by(KnowledgeDocument.created_at.desc()).all()
    return {
        "documents": [
            {"id": d.id, "filename": d.filename, "kind": d.kind, "chunks": d.chunk_count, "dataset_id": d.dataset_id, "created_at": d.created_at.isoformat()}
            for d in docs
        ]
    }


@router.get("/search")
def search_documents(q: str, k: int = 4, dataset_id: str | None = None, session_id: str = Depends(get_session_id)) -> dict:
    from ...rag.vector_store import search

    if not q.strip():
        raise HTTPException(status_code=422, detail="Query is required.")
    return {"results": search(session_id=session_id, query=q, k=min(max(k, 1), 10), dataset_id=dataset_id)}
