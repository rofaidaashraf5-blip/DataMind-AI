from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...db import get_db
from ...models import AnalysisRun, Conversation, Dataset, Message
from ..deps import get_session_id

router = APIRouter(prefix="/conversations", tags=["conversations"])


class CreateConversation(BaseModel):
    dataset_id: str | None = None
    title: str | None = None


@router.post("")
def create_conversation(payload: CreateConversation, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    if payload.dataset_id:
        ds = db.get(Dataset, payload.dataset_id)
        if ds is None or ds.session_id != session_id:
            raise HTTPException(status_code=404, detail="Dataset not found.")
    conv = Conversation(session_id=session_id, dataset_id=payload.dataset_id, title=(payload.title or "New analysis")[:200])
    db.add(conv)
    db.commit()
    return {"conversation": {"id": conv.id, "title": conv.title, "dataset_id": conv.dataset_id, "created_at": conv.created_at.isoformat(), "message_count": 0}}


@router.get("")
def list_conversations(db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    convs = db.query(Conversation).filter(Conversation.session_id == session_id).order_by(Conversation.created_at.desc()).limit(50).all()
    out = []
    for c in convs:
        count = db.query(Message).filter(Message.conversation_id == c.id).count()
        out.append({"id": c.id, "title": c.title, "dataset_id": c.dataset_id, "created_at": c.created_at.isoformat(), "message_count": count})
    return {"conversations": out}


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.session_id != session_id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = db.query(Message).filter(Message.conversation_id == conversation_id).order_by(Message.created_at.asc()).all()
    runs = db.query(AnalysisRun).filter(AnalysisRun.conversation_id == conversation_id).order_by(AnalysisRun.created_at.desc()).limit(20).all()
    return {
        "conversation": {"id": conv.id, "title": conv.title, "dataset_id": conv.dataset_id, "created_at": conv.created_at.isoformat()},
        "messages": [
            {"id": m.id, "role": m.role, "content": m.content, "payload": m.payload_json, "created_at": m.created_at.isoformat()}
            for m in messages
        ],
        "runs": [
            {"id": r.id, "request": r.request, "status": r.status, "provider": r.provider, "duration_ms": r.duration_ms, "created_at": r.created_at.isoformat()}
            for r in runs
        ],
    }


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: str, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.session_id != session_id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"deleted": True}
