from __future__ import annotations

from fastapi import APIRouter

from ...agents.providers import provider_status
from ...core.config import get_settings
from ...rag.embeddings import get_embedder
from ...tools import tool_catalog

router = APIRouter(tags=["system"])
settings = get_settings()


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "app": settings.app_name, "version": "1.0.0"}


@router.get("/config")
def config() -> dict:
    return {
        "app_name": settings.app_name,
        "provider": provider_status(),
        "limits": {
            "max_upload_mb": settings.max_upload_mb,
            "max_rows": settings.max_rows,
            "allowed_extensions": list(settings.allowed_extensions),
            "python_timeout_seconds": settings.python_timeout_seconds,
        },
        "tools": [{"name": t["name"], "description": t["description"], "category": t.get("category", "analysis")} for t in _tools()],
        "embeddings": get_embedder().name,
    }


def _tools() -> list[dict]:
    from ...tools import TOOLS

    return [{"name": s.name, "description": s.description, "category": s.category, "parameters": s.args_model.model_json_schema()} for s in TOOLS.values()]
