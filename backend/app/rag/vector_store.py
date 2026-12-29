"""Vector storage on top of SQLite: chunk rows + cosine similarity search."""
from __future__ import annotations

from typing import Any

import numpy as np

from ..core.logging import get_logger
from ..db import SessionLocal
from ..models import DocumentChunk, KnowledgeDocument
from .chunking import chunk_text
from .embeddings import get_embedder

log = get_logger(__name__)


def ingest_document(
    *,
    session_id: str,
    filename: str,
    text: str,
    dataset_id: str | None = None,
    kind: str = "document",
) -> dict[str, Any]:
    embedder = get_embedder()
    chunks = chunk_text(text)
    if not chunks:
        return {"document_id": None, "chunks": 0, "embedder": embedder.name}
    vectors = embedder.embed(chunks)
    with SessionLocal() as db:
        doc = KnowledgeDocument(session_id=session_id, dataset_id=dataset_id, filename=filename, kind=kind, chunk_count=len(chunks))
        db.add(doc)
        db.flush()
        db.add_all(
            [
                DocumentChunk(
                    document_id=doc.id,
                    session_id=session_id,
                    dataset_id=dataset_id,
                    chunk_index=i,
                    text=chunk,
                    embedding_json=vec,
                    embedding_model=embedder.name,
                )
                for i, (chunk, vec) in enumerate(zip(chunks, vectors))
            ]
        )
        db.commit()
        return {"document_id": doc.id, "chunks": len(chunks), "embedder": embedder.name}


def search(*, session_id: str, query: str, k: int = 4, dataset_id: str | None = None) -> list[dict[str, Any]]:
    embedder = get_embedder()
    query_vec = np.array(embedder.embed([query])[0], dtype=float)
    with SessionLocal() as db:
        q = db.query(DocumentChunk, KnowledgeDocument).join(KnowledgeDocument, DocumentChunk.document_id == KnowledgeDocument.id).filter(
            DocumentChunk.session_id == session_id
        )
        rows = q.all()
    if not rows:
        return []
    scored: list[dict[str, Any]] = []
    for chunk, doc in rows:
        vec = np.array(chunk.embedding_json or [], dtype=float)
        if vec.size != query_vec.size:
            continue
        denom = (np.linalg.norm(vec) * np.linalg.norm(query_vec)) or 1.0
        score = float(np.dot(vec, query_vec) / denom)
        # chunks tied to the active dataset rank above global knowledge on a tie
        if dataset_id and chunk.dataset_id == dataset_id:
            score += 0.02
        scored.append(
            {
                "score": round(score, 4),
                "text": chunk.text,
                "source": doc.filename,
                "document_id": doc.id,
                "chunk_index": chunk.chunk_index,
                "dataset_scoped": chunk.dataset_id is not None,
                "embedder": chunk.embedding_model,
            }
        )
    scored.sort(key=lambda r: r["score"], reverse=True)
    return scored[:k]
