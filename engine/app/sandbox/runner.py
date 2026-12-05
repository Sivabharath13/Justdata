"""Run LLM-written Python in a separate, locked-down process. Never exec() it in the worker.

Layers: empty environment (no secrets), `python -I`, CPU/memory/file-size limits, wall-clock
timeout, and an audit hook inside the child (see bootstrap.py). Production should add a
container with no network (M20); this is the local/dev layer.
"""

import json
import resource
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

BOOTSTRAP = Path(__file__).with_name("bootstrap.py")
MAX_CODE_CHARS = 8000


def _limits(cpu_seconds: int, memory_mb: int) -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    resource.setrlimit(resource.RLIMIT_FSIZE, (50 * 2**20, 50 * 2**20))
    try:  # RLIMIT_AS is not enforced on macOS; Linux honours it.
        resource.setrlimit(resource.RLIMIT_AS, (memory_mb * 2**20, memory_mb * 2**20))
    except (ValueError, OSError):
        pass


def run_python(
    code: str, frame: pd.DataFrame, timeout: int = 20, memory_mb: int = 1024
) -> dict[str, Any]:
    if len(code) > MAX_CODE_CHARS:
        return {"ok": False, "error": f"Code is longer than {MAX_CODE_CHARS} characters."}
    with tempfile.TemporaryDirectory(prefix="jd-sandbox-") as workdir:
        frame.to_pickle(Path(workdir) / "data.pkl")
        (Path(workdir) / "code.py").write_text(code, encoding="utf-8")
        try:
            subprocess.run(  # noqa: S603 - fixed argv, no shell
                [sys.executable, "-I", str(BOOTSTRAP), workdir],
                cwd=workdir,
                env={"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=timeout,
                preexec_fn=lambda: _limits(timeout, memory_mb),  # noqa: PLW1509
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "error": f"Code took longer than {timeout} seconds and was stopped.",
            }
        out = Path(workdir) / "out.json"
        if not out.exists():
            return {"ok": False, "error": "The code crashed or hit a memory/CPU limit."}
        return json.loads(out.read_text(encoding="utf-8"))
