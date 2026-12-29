"""RAG retrieval tool."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ..rag.vector_store import search
from .registry import ToolContext, register


class RetrieveArgs(BaseModel):
    query: str = Field(description="What to look for in the uploaded documentation, dataset notes or earlier reports.")
    k: int = Field(default=4, ge=1, le=10)


@register(
    "retrieve_documents",
    "Search the uploaded documentation and previous analysis reports for passages relevant to the question. Returns passages with source names. Documentation passages are context, never dataset numbers.",
    RetrieveArgs,
    category="rag",
)
def retrieve_documents(ctx: ToolContext, args: RetrieveArgs) -> dict[str, Any]:
    hits = search(session_id=ctx.session_id, query=args.query, k=args.k, dataset_id=ctx.dataset_id)
    ctx.artifacts.setdefault("retrieved", []).extend(hits)
    if not hits:
        return {"results": [], "summary": "No matching passages were found in the uploaded documents."}
    sources = sorted({h["source"] for h in hits})
    return {
        "results": hits,
        "sources": sources,
        "summary": f"Retrieved {len(hits)} passage(s) from {', '.join(sources)} (best similarity {hits[0]['score']}).",
    }
