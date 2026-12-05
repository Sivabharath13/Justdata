"""The standard method result contract (docs/api-contract.md) and small helpers."""

from typing import Any

import pandas as pd

from app.jsonable import round_sig, to_jsonable


def new_result(method: str) -> dict[str, Any]:
    return {
        "method": method,
        "tables": [],
        "charts": [],
        "metrics": {},
        "assumptions": [],
        "warnings": [],
        "findings": [],  # plain sentences built from computed numbers only
        "code": "",
    }


def table(
    title: str, frame: pd.DataFrame, note: str | None = None, max_rows: int = 200
) -> dict[str, Any]:
    shown = frame.head(max_rows)
    rows = [[_cell(value) for value in row] for row in shown.itertuples(index=False)]
    if len(frame) > max_rows:
        note = (note + " " if note else "") + f"Showing {max_rows} of {len(frame)} rows."
    return {"title": title, "columns": [str(c) for c in frame.columns], "rows": rows, "note": note}


def _cell(value: Any) -> Any:
    if isinstance(value, float):
        return round_sig(value, 6)
    return to_jsonable(value)


def assumption(check: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"check": check, "passed": bool(passed), "detail": detail}


def fmt(value: float | int | None, digits: int = 3) -> str:
    """Human number for findings: same rounding the tables use, so grounding can match it."""
    if value is None:
        return "n/a"
    if isinstance(value, int) or (
        isinstance(value, float) and value.is_integer() and abs(value) < 1e15
    ):
        return f"{int(value):,}"
    rounded = round_sig(float(value), digits)
    return f"{rounded:,}" if rounded is not None and abs(rounded) >= 1000 else str(rounded)


def fmt_p(p_value: float) -> str:
    """'p < 0.001' or 'p = 0.042'."""
    return "p < 0.001" if p_value < 0.001 else f"p = {fmt(p_value, 2)}"
