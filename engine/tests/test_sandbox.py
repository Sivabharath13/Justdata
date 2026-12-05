"""The Python sandbox runs analysis code and blocks network, secrets, shell and runaway loops."""

from pathlib import Path

import pandas as pd
import pytest

from app.sandbox.runner import run_python

FRAME = pd.DataFrame({"g": ["a", "b", "a"], "v": [1, 2, 3]})
ENV_FILE = Path(__file__).resolve().parents[1] / ".env.example"


def test_runs_pandas_and_returns_a_table() -> None:
    output = run_python('result = df.groupby("g")["v"].sum()', FRAME)
    assert output["ok"] is True
    assert output["result"]["rows"] == [["a", 4], ["b", 2]]


def test_scipy_result_matches_reference() -> None:
    output = run_python("result = float(stats.ttest_ind([1, 2, 3], [4, 5, 6]).pvalue)", FRAME)
    assert output["result"] == pytest.approx(0.0213116, rel=1e-4)


@pytest.mark.parametrize(
    "code",
    [
        'import socket; socket.create_connection(("example.com", 80))',
        f'open("{ENV_FILE}").read()',
        'import os; os.system("ls")',
        'import sys; sys.modules["subprocess"].run(["ls"])',
        'open("/tmp/jd-sandbox-escape.txt", "w")',
    ],
)
def test_blocks_escape_attempts(code: str) -> None:
    output = run_python(code, FRAME)
    assert output["ok"] is False
    assert "PermissionError" in output["error"]


def test_stops_runaway_code() -> None:
    output = run_python("while True: pass", FRAME, timeout=2)
    assert output["ok"] is False
    assert "longer than 2 seconds" in output["error"]
