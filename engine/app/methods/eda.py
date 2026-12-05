"""EDA: always runs. Overview, numeric summary, distributions and top categories."""

from typing import Any

import numpy as np
import pandas as pd

from app.charts import echarts
from app.methods.base import fmt, new_result, table

EXCLUDE_SEMANTIC = {"id", "pii", "free_text"}


def numeric_columns(frame: pd.DataFrame, meta: dict[str, Any]) -> list[str]:
    return [
        column for column in frame.columns
        if meta[column].dtype in ("int", "float") and meta[column].semantic_type not in EXCLUDE_SEMANTIC
    ]  # fmt: skip


def category_columns(frame: pd.DataFrame, meta: dict[str, Any]) -> list[str]:
    return [column for column in frame.columns if meta[column].semantic_type == "category"]


def run_eda(frame: pd.DataFrame, meta: dict[str, Any]) -> dict[str, Any]:
    result = new_result("eda")
    rows, cols = frame.shape
    missing_cells = int(frame.isna().sum().sum())
    result["metrics"] = {
        "rows": rows,
        "columns": cols,
        "missing_cells_pct": round(missing_cells / max(rows * cols, 1) * 100, 2),
    }
    numeric = numeric_columns(frame, meta)
    if numeric:
        summary = frame[numeric].astype("float64").describe().T.reset_index()
        summary.columns = ["column", "count", "mean", "std", "min", "p25", "median", "p75", "max"]
        result["tables"].append(table("Numeric columns", summary))
        first = numeric[0]
        values = frame[first].dropna().astype("float64")
        if len(values) > 1:
            counts, edges = np.histogram(values, bins=min(20, max(5, int(np.sqrt(len(values))))))
            result["charts"].append(
                echarts.histogram(
                    f"Distribution of {first}", counts.tolist(), edges.tolist(), first
                )
            )
    categories = category_columns(frame, meta)
    if categories:
        first = categories[0]
        counts = frame[first].value_counts().head(15)
        result["charts"].append(
            echarts.bar(
                f"Rows by {first}", counts.index.tolist(), {"rows": counts.tolist()}, first, "rows"
            )
        )
    result["findings"].append(
        f"The data has {fmt(rows)} rows and {fmt(cols)} columns; "
        f"{fmt(result['metrics']['missing_cells_pct'])}% of cells are empty."
    )
    result["code"] = "df.describe(); df.isna().mean(); df[col].value_counts()"
    return result
