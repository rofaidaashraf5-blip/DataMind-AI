"""Request/response models for the agent and dataset APIs."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AgentRunRequest(BaseModel):
    request: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    dataset_id: str | None = None


class ToolCallOut(BaseModel):
    tool: str
    status: str
    arguments: dict[str, Any] = {}
    duration_ms: float | None = None
    summary: str | None = None
    error: str | None = None


class AgentRunResponse(BaseModel):
    run_id: str
    conversation_id: str
    answer: str
    findings: list[dict[str, Any]] = []
    charts: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    plan: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []
    tool_calls: list[ToolCallOut] = []
    followups: list[str] = []
    limitations: list[str] = []
    critique: dict[str, Any] = {}
    provider: str
    provider_mode: str
    status: str
    duration_ms: float


class DatasetOut(BaseModel):
    id: str
    name: str
    original_filename: str
    rows: int
    columns: int
    size_bytes: int
    is_demo: bool
    created_at: str
    quality_score: float | None = None


class ConversationOut(BaseModel):
    id: str
    title: str
    dataset_id: str | None
    created_at: str
    message_count: int = 0


class ReportOut(BaseModel):
    id: str
    title: str
    dataset_id: str | None
    created_at: str
    summary: str = ""
    formats: list[str] = []


class ConfigOut(BaseModel):
    app_name: str
    provider: dict[str, Any]
    limits: dict[str, Any]
    tools: list[dict[str, Any]]
    embeddings: str
