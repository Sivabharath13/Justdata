"""Cleaning for one analysis. Works on a copy; ds_{id} (the original) is never changed. Every step is logged."""

from typing import Any

import pandas as pd

from app.quality.operations import drop_duplicate_rows


def clean_for_analysis(
    frame: pd.DataFrame, columns_used: list[str]
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    log: list[dict[str, Any]] = [{
        "action": "load", "rows_affected": len(frame),
        "detail": "Loaded a working copy; the uploaded data stays unchanged.",
    }]  # fmt: skip
    data, duplicates = drop_duplicate_rows(frame.copy())
    if duplicates:
        log.append({"action": "drop_duplicate_rows", "rows_affected": duplicates,
                    "detail": "Removed rows that were exact copies of another row."})  # fmt: skip

    for column in columns_used:
        if column not in data.columns:
            continue
        series = data[column]
        if pd.api.types.is_string_dtype(series) or series.dtype == object:
            stripped = series.astype("string").str.strip()
            changed = int((stripped != series.astype("string")).fillna(False).sum())
            empty = stripped.eq("").fillna(False)
            data[column] = stripped.mask(empty)
            if changed:
                log.append({"action": "trim_whitespace", "column": column, "rows_affected": changed,
                            "detail": "Removed spaces around text values."})  # fmt: skip

    required = [c for c in columns_used if c in data.columns]
    if required:
        before = len(data)
        data = data.dropna(subset=required)
        dropped = before - len(data)
        if dropped:
            log.append({"action": "drop_missing", "column": ", ".join(required)[:190], "rows_affected": dropped,
                        "detail": "Removed rows missing a value in a column this analysis needs."})  # fmt: skip
    log.append(
        {"action": "ready", "rows_affected": len(data), "detail": "Rows used for the analysis."}
    )
    return data.reset_index(drop=True), log
