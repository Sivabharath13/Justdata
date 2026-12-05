"""Runs inside the sandbox process: load the data, lock the process down, run the LLM's code.

Started as `python -I bootstrap.py <workdir>` with an empty environment (no DB credentials,
no API keys). After the analysis libraries are imported, an audit hook blocks network,
subprocesses, native code loading, new risky imports and file access outside the work dir
and the Python install. The code must put its answer in `result`.
"""

import io
import json
import math
import os
import sys
from contextlib import redirect_stdout

import numpy as np
import pandas as pd
import scipy.stats as stats
import sklearn  # noqa: F401 - imported before lock-down so lazy loading works
import statsmodels.api as sm

MAX_ROWS = 200
MAX_STDOUT = 4000
BLOCKED_EVENTS = (
    "socket.", "subprocess.", "os.system", "os.exec", "os.spawn", "os.fork", "os.posix_spawn",
    "os.kill", "os.remove", "os.rename", "os.rmdir", "shutil.", "ctypes.", "urllib.", "http.",
    "ftplib.", "smtplib.", "webbrowser.", "sqlite3.connect", "winreg.",
)  # fmt: skip
BLOCKED_IMPORTS = (
    "socket", "ssl", "subprocess", "multiprocessing", "ctypes", "urllib", "http", "requests",
    "httpx", "ftplib", "smtplib", "pymysql", "sqlalchemy", "asyncio", "shutil", "pty", "signal",
    "importlib", "pickle", "marshal", "app",
)  # fmt: skip


def _allowed_roots(workdir: str) -> tuple[str, ...]:
    roots = {
        os.path.realpath(workdir),
        os.path.realpath(sys.prefix),
        os.path.realpath(sys.base_prefix),
    }
    roots |= {os.path.realpath(p) for p in sys.path if p and os.path.isdir(p)}
    roots.discard(os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "..")))
    return tuple(roots)


def _lock_down(workdir: str) -> None:
    roots = _allowed_roots(workdir)
    work = os.path.realpath(workdir)

    def hook(event: str, args: tuple) -> None:
        if event.startswith(BLOCKED_EVENTS):
            raise PermissionError(f"blocked in sandbox: {event}")
        if event == "import" and str(args[0]).split(".")[0] in BLOCKED_IMPORTS:
            raise PermissionError(f"import blocked in sandbox: {args[0]}")
        if event == "open" and isinstance(args[0], str | bytes):
            path = os.path.realpath(os.fsdecode(args[0]))
            writing = isinstance(args[1], str) and any(m in args[1] for m in "wax+")
            if writing and not path.startswith(work):
                raise PermissionError("writing outside the sandbox is blocked")
            if not path.startswith(roots):
                raise PermissionError("reading outside the sandbox is blocked")

    sys.addaudithook(hook)


def _jsonable(value: object) -> object:
    if isinstance(value, pd.DataFrame):
        frame = value.head(MAX_ROWS).reset_index()
        if list(frame.columns)[0] == "index" and isinstance(value.index, pd.RangeIndex):
            frame = frame.drop(columns="index")
        return {"type": "table", "columns": [str(c) for c in frame.columns],
                "rows": [[_jsonable(v) for v in row] for row in frame.itertuples(index=False)],
                "total_rows": len(value)}  # fmt: skip
    if isinstance(value, pd.Series):
        return _jsonable(value.to_frame())
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(v) for v in value[:MAX_ROWS]]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or isinstance(value, bool | int | float | str):
        return value
    return str(value)


def main() -> None:
    workdir = sys.argv[1]
    # Written by the worker and read before any LLM code runs.
    frame = pd.read_pickle(os.path.join(workdir, "data.pkl"))  # noqa: S301
    with open(os.path.join(workdir, "code.py"), encoding="utf-8") as handle:
        code = handle.read()
    _lock_down(workdir)
    scope = {"df": frame, "pd": pd, "np": np, "stats": stats, "sm": sm, "result": None}
    stdout = io.StringIO()
    output: dict[str, object] = {"ok": True}
    try:
        with redirect_stdout(stdout):
            exec(compile(code, "analysis.py", "exec"), scope)  # noqa: S102 - this IS the sandbox
        output["result"] = _jsonable(scope.get("result"))
    except BaseException as error:  # noqa: BLE001 - report every failure back to the LLM
        output = {"ok": False, "error": f"{type(error).__name__}: {error}"[:1000]}
    output["stdout"] = stdout.getvalue()[:MAX_STDOUT]
    with open(os.path.join(workdir, "out.json"), "w", encoding="utf-8") as handle:
        json.dump(output, handle, default=str)


if __name__ == "__main__":
    main()
