"""A small, explicit tool registry with Pydantic-validated arguments.

The agent never calls a Python function directly: it names a tool and passes
arguments, which are validated against the tool's schema before execution.
Every call is recorded with its real status, duration and output.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import BaseModel, ValidationError as PydanticValidationError

from ..core.errors import ToolExecutionError
from ..core.logging import get_logger

log = get_logger(__name__)


@dataclass
class ToolContext:
    """Everything a tool may touch, scoped to one session."""

    session_id: str
    dataset_id: str | None = None
    conversation_id: str | None = None
    artifacts: dict[str, Any] = field(default_factory=dict)

    def chart_sink(self) -> list[dict]:
        return self.artifacts.setdefault("charts", [])

    def table_sink(self) -> list[dict]:
        return self.artifacts.setdefault("tables", [])


@dataclass
class ToolResult:
    """The recorded outcome of one tool call."""

    tool: str
    status: str
    arguments: dict[str, Any] = field(default_factory=dict)
    output: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    error: str | None = None
    duration_ms: float = 0.0


@dataclass
class ToolSpec:
    name: str
    description: str
    args_model: type[BaseModel]
    fn: Callable[..., dict[str, Any]]
    category: str = "analysis"

    def schema(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.args_model.model_json_schema(),
        }


TOOLS: dict[str, ToolSpec] = {}


def register(name: str, description: str, args_model: type[BaseModel], category: str = "analysis"):
    def decorator(fn: Callable[..., dict[str, Any]]):
        TOOLS[name] = ToolSpec(name=name, description=description, args_model=args_model, fn=fn, category=category)
        return fn

    return decorator


def tool_catalog() -> list[dict[str, Any]]:
    return [spec.schema() for spec in TOOLS.values()]


def execute_tool(name: str, arguments: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    started = time.perf_counter()
    spec = TOOLS.get(name)
    if spec is None:
        return {
            "tool": name,
            "status": "error",
            "error": f"Unknown tool '{name}'. Available tools: {', '.join(sorted(TOOLS))}",
            "arguments": arguments,
            "duration_ms": 0.0,
        }
    try:
        args = spec.args_model.model_validate(arguments or {})
    except PydanticValidationError as exc:
        return {
            "tool": name,
            "status": "error",
            "error": "Invalid arguments for tool: " + "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()),
            "arguments": arguments,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }
    try:
        output = spec.fn(ctx, args)
        status = "ok"
        error = None
    except ToolExecutionError as exc:
        output, status, error = {}, "error", exc.message
    except Exception as exc:  # noqa: BLE001 - a failing tool must not kill the graph
        log.exception("tool %s failed", name)
        output, status, error = {}, "error", f"{type(exc).__name__}: {exc}"
    duration = round((time.perf_counter() - started) * 1000, 1)
    summary = output.pop("summary", "") if isinstance(output, dict) else ""
    return {
        "tool": name,
        "status": status,
        "error": error,
        "arguments": args.model_dump(mode="json"),
        "output": output,
        "summary": summary,
        "duration_ms": duration,
    }
