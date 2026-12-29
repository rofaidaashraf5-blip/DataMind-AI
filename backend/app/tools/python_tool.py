"""Sandboxed Python analysis tool.

The agent's code runs in a separate process with a whitelisted import set, a
trimmed builtins table, CPU/memory/file-size rlimits and a hard wall-clock
timeout. Nothing it does can touch the API process.
"""
from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from ..core.config import get_settings
from ..core.errors import ToolExecutionError
from ..services.dataset_service import canonical_csv, load_dataframe
from .registry import ToolContext, register

settings = get_settings()
WORKER = Path(__file__).with_name("sandbox_worker.py")
FORBIDDEN = (
    "__import__", "open(", "eval(", "exec(", "subprocess", "socket", "os.system", "shutil", "pathlib",
    "read_csv", "read_parquet", "read_pickle", "read_excel", "read_json", "read_sql", "to_pickle", "to_csv",
    "import os", "import sys", "import socket", "import subprocess", "__class__", "__subclasses__", "__globals__",
)


class PythonArgs(BaseModel):
    code: str = Field(
        description=(
            "Python code using pandas as `pd`, numpy as `np`, and the dataset pre-loaded as `df`. "
            "Assign your answer to a variable named `result` (dict/list/DataFrame/Series). Use print() for notes."
        )
    )
    purpose: str = Field(default="", description="One sentence on what this computation produces.")


@register(
    "execute_safe_python_analysis",
    "Execute pandas/numpy Python in a sandboxed subprocess against the dataset (`df`) and return whatever is assigned to `result`. Use for custom metrics that SQL or the built-in tools cannot express.",
    PythonArgs,
    category="analysis",
)
def execute_safe_python_analysis(ctx: ToolContext, args: PythonArgs) -> dict[str, Any]:
    if not ctx.dataset_id:
        raise ToolExecutionError("No dataset is attached to this conversation.")
    code = args.code
    lowered = code.lower()
    for token in FORBIDDEN:
        if token in lowered:
            raise ToolExecutionError(f"Code contains a forbidden construct: {token}")
    if len(code) > 6000:
        raise ToolExecutionError("Code is longer than the 6000 character sandbox limit.")
    csv_path = canonical_csv(ctx.dataset_id)
    if not csv_path.exists():
        raise ToolExecutionError("Dataset file is missing.")
    load_dataframe(ctx.dataset_id)  # validates the dataset is readable

    with tempfile.TemporaryDirectory(prefix="datamind-sandbox-") as tmp:
        payload_path = Path(tmp) / "payload.json"
        out_path = Path(tmp) / "result.json"
        payload_path.write_text(
            json.dumps(
                {
                    "csv_path": str(csv_path),
                    "code": code,
                    "out_path": str(out_path),
                    "max_output_chars": settings.python_max_output_chars,
                }
            ),
            encoding="utf-8",
        )

        def _limits() -> None:  # pragma: no cover - child process hook
            os.setsid()
            mem = settings.python_memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
            resource.setrlimit(resource.RLIMIT_CPU, (settings.python_timeout_seconds, settings.python_timeout_seconds + 2))
            resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

        try:
            proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
                [sys.executable, "-I", str(WORKER), str(payload_path)],
                capture_output=True,
                text=True,
                timeout=settings.python_timeout_seconds,
                preexec_fn=_limits,
                cwd=tmp,
                env={"PATH": "/usr/bin:/bin", "PYTHONHASHSEED": "0"},
            )
        except subprocess.TimeoutExpired as exc:
            raise ToolExecutionError(f"Sandbox timed out after {settings.python_timeout_seconds}s.") from exc

        if not out_path.exists():
            detail = (proc.stderr or proc.stdout or "").strip()[-800:]
            raise ToolExecutionError(f"Sandbox exited with code {proc.returncode} without a result. {detail}")
        payload = json.loads(out_path.read_text(encoding="utf-8"))

    if not payload.get("ok"):
        raise ToolExecutionError(f"Analysis code raised: {payload.get('error')}")
    result = payload.get("result")
    preview = ""
    if isinstance(result, dict) and result.get("type") == "dataframe":
        preview = f"{len(result.get('rows', []))} rows x {len(result.get('columns', []))} columns"
    return {
        "result": result,
        "stdout": payload.get("stdout", ""),
        "purpose": args.purpose,
        "summary": f"Sandboxed Python finished in a separate process. Output: {preview or _short(result)}",
    }


def _short(value: Any) -> str:
    text = json.dumps(value, default=str)
    return text[:220] + ("…" if len(text) > 220 else "")
