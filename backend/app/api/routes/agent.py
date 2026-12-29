from __future__ import annotations

import json
import time
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ...agents.providers import provider_status
from ...agents.runner import run_agent, stream_agent
from ...db import SessionLocal, get_db
from ...models import AnalysisRun, Conversation, Dataset, Message
from ...schemas.agent import AgentRunRequest
from ..deps import get_session_id

router = APIRouter(prefix="/agent", tags=["agent"])


def _prepare(db: Session, payload: AgentRunRequest, session_id: str) -> tuple[Conversation, Dataset | None, list[dict]]:
    dataset = None
    if payload.dataset_id:
        dataset = db.get(Dataset, payload.dataset_id)
        if dataset is None or dataset.session_id != session_id:
            raise HTTPException(status_code=404, detail="Dataset not found.")
    if payload.conversation_id:
        conv = db.get(Conversation, payload.conversation_id)
        if conv is None or conv.session_id != session_id:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        if dataset and conv.dataset_id != dataset.id:
            conv.dataset_id = dataset.id
    else:
        conv = Conversation(session_id=session_id, dataset_id=payload.dataset_id, title=payload.request[:120])
        db.add(conv)
    if conv.title in ("New analysis", "") and payload.request:
        conv.title = payload.request[:120]
    db.commit()
    history = [
        {"role": m.role, "content": m.content}
        for m in db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.created_at.asc()).all()[-8:]
    ]
    return conv, dataset, history


def _persist(result: dict, conv: Conversation, dataset: Dataset | None, request: str, session_id: str, started: float) -> str:
    with SessionLocal() as db:
        run = AnalysisRun(
            conversation_id=conv.id,
            dataset_id=dataset.id if dataset else None,
            request=request,
            plan_json={"steps": result.get("plan", [])},
            trace_json={"trace": result.get("trace", []), "tool_calls": result.get("tool_calls", [])},
            findings_json={"findings": result.get("findings", []), "limitations": result.get("limitations", []), "critique": result.get("critique", {})},
            status=result.get("status", "completed"),
            provider=result.get("provider", "local"),
            duration_ms=result.get("duration_ms", round((time.time() - started) * 1000, 1)),
        )
        db.add(run)
        db.add(Message(conversation_id=conv.id, role="user", content=request))
        db.add(
            Message(
                conversation_id=conv.id,
                role="assistant",
                content=result.get("answer", ""),
                payload_json={
                    "run_id": run.id,
                    "charts": result.get("charts", []),
                    "tables": result.get("tables", []),
                    "findings": result.get("findings", []),
                    "tool_calls": result.get("tool_calls", []),
                    "trace": result.get("trace", []),
                    "followups": result.get("followups", []),
                    "limitations": result.get("limitations", []),
                    "plan": result.get("plan", []),
                    "provider": result.get("provider"),
                    "provider_mode": result.get("provider_mode"),
                    "duration_ms": result.get("duration_ms"),
                    "critique": result.get("critique", {}),
                },
            )
        )
        db.commit()
        return run.id


@router.post("/run")
def run(payload: AgentRunRequest, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    started = time.time()
    conv, dataset, history = _prepare(db, payload, session_id)
    profile = (dataset.profile_json or {}) if dataset else {}
    result = run_agent(
        session_id=session_id,
        conversation_id=conv.id,
        dataset_id=dataset.id if dataset else None,
        request=payload.request,
        history=history,
        profile=profile,
    )
    run_id = _persist(result, conv, dataset, payload.request, session_id, started)
    return {"run_id": run_id, "conversation_id": conv.id, **{k: v for k, v in result.items() if k != "tool_results"}}


@router.post("/stream")
def stream(payload: AgentRunRequest, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> StreamingResponse:
    started = time.time()
    conv, dataset, history = _prepare(db, payload, session_id)
    profile = (dataset.profile_json or {}) if dataset else {}
    conversation_id = conv.id
    dataset_id = dataset.id if dataset else None

    def event_stream() -> Iterator[str]:
        final_result: dict = {}
        yield f"data: {json.dumps({'type': 'conversation', 'conversation_id': conversation_id})}\n\n"
        for event in stream_agent(
            session_id=session_id,
            conversation_id=conversation_id,
            dataset_id=dataset_id,
            request=payload.request,
            history=history,
            profile=profile,
        ):
            if event.get("type") == "result":
                final_result = event
            yield f"data: {json.dumps(event, default=str)}\n\n"
        if final_result:
            run_id = _persist(final_result, conv, dataset, payload.request, session_id, started)
            yield f"data: {json.dumps({'type': 'saved', 'run_id': run_id, 'conversation_id': conversation_id})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db), session_id: str = Depends(get_session_id)) -> dict:
    run_row = db.get(AnalysisRun, run_id)
    if run_row is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    conv = db.get(Conversation, run_row.conversation_id)
    if conv is None or conv.session_id != session_id:
        raise HTTPException(status_code=404, detail="Run not found.")
    return {
        "run": {
            "id": run_row.id,
            "request": run_row.request,
            "status": run_row.status,
            "provider": run_row.provider,
            "duration_ms": run_row.duration_ms,
            "created_at": run_row.created_at.isoformat(),
            "plan": run_row.plan_json,
            "trace": run_row.trace_json,
            "findings": run_row.findings_json,
        }
    }


@router.get("/status")
def status() -> dict:
    return provider_status()
