"""Runs inside a restricted child process. Never imported by the app.

The parent process passes a JSON payload path; the worker loads the dataset
into a restricted namespace, runs the agent's code, and writes a JSON result.
Imports are whitelisted, builtins are trimmed, and the OS-level limits
(CPU, memory, file size, wall clock) are applied by the parent.
"""
from __future__ import annotations

import builtins
import io
import json
import math
import sys
import traceback
from contextlib import redirect_stdout

# Blocklist rather than allowlist: pandas/numpy pull in many stdlib internals
# (_io, _ctypes-free helpers, encodings...), so the guard blocks the modules
# that reach the OS, the network or the interpreter instead.
BLOCKED_MODULES = {
    "os", "sys", "socket", "subprocess", "shutil", "ctypes", "importlib",
    "pathlib", "tempfile", "multiprocessing", "threading", "http", "urllib",
    "requests", "httpx", "pickle", "marshal", "builtins", "gc", "inspect",
    "pty", "signal", "resource", "webbrowser", "ftplib", "smtplib", "telnetlib",
}

SAFE_BUILTIN_NAMES = [
    "abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter", "float", "format",
    "frozenset", "int", "isinstance", "len", "list", "map", "max", "min", "pow", "print",
    "range", "repr", "reversed", "round", "set", "slice", "sorted", "str", "sum", "tuple", "zip",
    "True", "False", "None", "Exception", "ValueError", "TypeError", "KeyError", "IndexError",
    "ZeroDivisionError", "ArithmeticError", "AttributeError", "StopIteration", "NotImplementedError",
]


def main() -> int:
    payload_path = sys.argv[1]
    with open(payload_path, encoding="utf-8") as fh:
        payload = json.load(fh)
    out_path = payload["out_path"]
    result: dict = {"ok": False, "error": None, "result": None, "stdout": ""}

    import pandas as pd  # noqa: F401  (imported with the real import machinery)
    import numpy as np  # noqa: F401

    real_import = builtins.__import__

    def guarded_import(name, *a, **kw):
        root = name.split(".")[0]
        if root in BLOCKED_MODULES:
            raise ImportError(f"import of '{name}' is blocked inside the analysis sandbox")
        return real_import(name, *a, **kw)

    safe_builtins = {name: getattr(builtins, name) for name in SAFE_BUILTIN_NAMES if hasattr(builtins, name)}
    safe_builtins["__import__"] = guarded_import
    safe_builtins["open"] = None

    df = pd.read_csv(payload["csv_path"], low_memory=False)
    buffer = io.StringIO()
    namespace = {
        "__builtins__": safe_builtins,
        "pd": pd,
        "np": np,
        "df": df,
        "math": math,
        "json": json,
        "result": None,
    }
    try:
        with redirect_stdout(buffer):
            exec(compile(payload["code"], "<analysis>", "exec"), namespace)  # noqa: S102 - sandboxed by design
        raw = namespace.get("result")
        result["result"] = _jsonable(raw)
        result["ok"] = True
    except Exception:  # noqa: BLE001
        result["error"] = traceback.format_exc(limit=3).strip().splitlines()[-1]
        result["traceback"] = traceback.format_exc(limit=3)
    result["stdout"] = buffer.getvalue()[: payload.get("max_output_chars", 20000)]
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, default=str)
    return 0 if result["ok"] else 1


def _jsonable(value):
    import numpy as _np
    import pandas as _pd

    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (_np.integer,)):
        return int(value)
    if isinstance(value, (_np.floating,)):
        return float(value)
    if isinstance(value, _pd.DataFrame):
        return {"type": "dataframe", "columns": [str(c) for c in value.columns], "rows": json.loads(value.head(50).to_json(orient="records", date_format="iso"))}
    if isinstance(value, _pd.Series):
        return {"type": "series", "name": str(value.name), "values": json.loads(value.head(100).to_json(date_format="iso"))}
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in list(value.items())[:200]}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in list(value)[:200]]
    return str(value)


if __name__ == "__main__":
    sys.exit(main())
