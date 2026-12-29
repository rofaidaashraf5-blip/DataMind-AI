"""Single-process entrypoint: the FastAPI app plus the exported Next.js frontend.

The frontend is built with `STATIC_EXPORT=1` into `frontend/out` and copied to
`backend/static` by the root Dockerfile. Every API route is registered before the
static mount, so /api, /docs and /openapi.json keep working and everything else
falls through to the exported pages.
"""
from __future__ import annotations

from pathlib import Path

from fastapi.staticfiles import StaticFiles

from app.main import app

STATIC_DIR = Path(__file__).parent / "static"

if STATIC_DIR.is_dir():
    # Drop the JSON root route from app.main so "/" serves the landing page.
    app.router.routes = [
        route
        for route in app.router.routes
        if not (getattr(route, "path", None) == "/" and "GET" in (getattr(route, "methods", None) or set()))
    ]
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="frontend")
