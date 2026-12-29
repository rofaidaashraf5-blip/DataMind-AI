"""DataMind AI - FastAPI application."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.routes import agent, conversations, datasets, documents, health, reports
from .core.config import get_settings
from .core.errors import DataMindError
from .core.logging import configure_logging, get_logger
from .db import init_db

settings = get_settings()
log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings.ensure_dirs()
    init_db()
    log.info("DataMind AI starting | provider=%s model=%s", settings.llm_provider, settings.gemini_model if settings.llm_provider == "gemini" else "")
    yield
    log.info("DataMind AI stopping")


app = FastAPI(
    title="DataMind AI",
    description="Autonomous AI data analyst: LangGraph agent, real tool calls, RAG, reports.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.exception_handler(DataMindError)
async def datamind_error_handler(_request: Request, exc: DataMindError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"error": exc.code, "message": exc.message, "details": exc.details})


@app.exception_handler(Exception)
async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:  # pragma: no cover
    log.exception("unhandled error")
    return JSONResponse(status_code=500, content={"error": "internal_error", "message": str(exc)})


for router in (health.router, datasets.router, conversations.router, agent.router, documents.router, reports.router):
    app.include_router(router, prefix=settings.api_prefix)


@app.get("/")
def root() -> dict:
    return {"app": settings.app_name, "docs": "/docs", "api": settings.api_prefix}
