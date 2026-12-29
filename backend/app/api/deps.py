"""Shared dependencies: session isolation and dataset lookup."""
from __future__ import annotations

import re

from fastapi import Header, HTTPException, Request

SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def get_session_id(request: Request, x_session_id: str | None = Header(default=None, alias="X-Session-Id")) -> str:
    candidate = x_session_id or request.cookies.get("datamind_session")
    if candidate and SESSION_RE.match(candidate):
        return candidate
    raise HTTPException(status_code=400, detail="A valid X-Session-Id header is required for this endpoint.")
