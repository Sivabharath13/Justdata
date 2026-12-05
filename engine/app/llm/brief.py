"""The data profile the LLM reads: column facts and summaries, never raw rows.

PII and id columns show no values. Free-text columns show only length facts; the LLM can ask
for a few masked snippets through run_python/run_sql, which return at most 200 rows.
"""

import re
from typing import Any

import pandas as pd

from app.jsonable import round_sig, to_jsonable
from app.repository import ColumnMeta

TOP_VALUES = 8
MAX_VALUE_CHARS = 60
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
LONG_DIGITS = re.compile(r"\d[\d\s().-]{6,}\d")


def mask(text: str) -> str:
    """Hide e-mail addresses and phone/account-like digit runs."""
    return LONG_DIGITS.sub("[number]", EMAIL.sub("[email]", text))


def _short(value: Any) -> Any:
    if isinstance(value, str):
        value = mask(value)
        return value if len(value) <= MAX_VALUE_CHARS else value[:MAX_VALUE_CHARS] + "..."
    return to_jsonable(value)


def _numeric(series: pd.Series) -> dict[str, Any]:
    values = pd.to_numeric(series, errors="coerce").dropna()
    if values.empty:
        return {}
    q1, q3 = values.quantile([0.25, 0.75])
    iqr = q3 - q1
    outliers = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum()) if iqr > 0 else 0
    return {
        "min": round_sig(float(values.min()), 6), "max": round_sig(float(values.max()), 6),
        "mean": round_sig(float(values.mean()), 6), "median": round_sig(float(values.median()), 6),
        "std": round_sig(float(values.std()), 6) if len(values) > 1 else None, "outliers_iqr": outliers,
    }  # fmt: skip


def _column(series: pd.Series, meta: ColumnMeta) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "name": meta.name, "original_name": _short(meta.original_name), "type": meta.dtype,
        "semantic": meta.semantic_type, "missing_pct": meta.missing_pct, "unique": meta.n_unique,
    }  # fmt: skip
    if meta.semantic_type in ("pii", "id"):
        entry["note"] = "values hidden (personal data or identifier)"
    elif meta.dtype in ("int", "float"):
        entry["stats"] = _numeric(series)
    elif meta.dtype == "date":
        dates = pd.to_datetime(series, errors="coerce").dropna()
        if not dates.empty:
            entry["range"] = [str(dates.min().date()), str(dates.max().date())]
    elif meta.semantic_type == "free_text":
        lengths = series.dropna().astype(str).str.len()
        entry["note"] = "free text; content not shown here"
        entry["avg_length"] = round_sig(float(lengths.mean()), 3) if not lengths.empty else 0
    else:
        counts = series.value_counts(dropna=True).head(TOP_VALUES)
        entry["top_values"] = [[_short(k), int(v)] for k, v in counts.items()]
    return entry


def dataset_brief(frame: pd.DataFrame, columns: list[ColumnMeta]) -> dict[str, Any]:
    present = [c for c in columns if c.name in frame.columns]
    red_flags = [
        f"{c.name}: {c.missing_pct}% missing"
        for c in present
        if c.missing_pct and c.missing_pct >= 20
    ]
    duplicates = int(frame.duplicated().sum())
    if duplicates:
        red_flags.append(f"{duplicates} exact duplicate rows")
    red_flags += [f"{c.name}: only one value" for c in present if c.n_unique <= 1]
    return {
        "rows": len(frame),
        "columns": [_column(frame[c.name], c) for c in present],
        "red_flags": red_flags,
    }
