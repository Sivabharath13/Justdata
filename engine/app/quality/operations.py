"""Approved data quality fixes, replayed on the in-memory working copy for every analysis.

Only the actions in OPERATIONS exist. Each step is checked against the current frame before it
runs; a step that no longer fits (column gone, wrong type, bad params) is skipped and logged,
never guessed. The stored ds_{id} table is never written: this module only sees a DataFrame.
"""

from collections.abc import Callable
from dataclasses import replace
from typing import Any, Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.ingest.types import to_numeric
from app.jsonable import round_sig
from app.repository import AppliedStep, ColumnMeta

UNKNOWN = "Unknown"


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FillParams(Params):
    strategy: Literal["median", "mean", "mode", "constant"]


class CapParams(Params):
    k: float = Field(default=1.5, ge=1.0, le=5.0)


class StepSkipped(Exception):
    """The step does not fit the data any more; the reason is safe to show to the user."""


Result = tuple[pd.DataFrame, int, str]


def drop_duplicate_rows(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Shared with the per-analysis cleaner (M06)."""
    duplicates = int(frame.duplicated().sum())
    return (frame.drop_duplicates() if duplicates else frame), duplicates


def _numeric(frame: pd.DataFrame, column: str) -> pd.Series:
    series = frame[column]
    if not pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        raise StepSkipped(f"{column} is no longer a number column")
    return series


def _duplicates(frame: pd.DataFrame, _column: str, _params: Params) -> Result:
    data, count = drop_duplicate_rows(frame)
    return data, count, f"Removed {count:,} duplicate rows."


def _drop_column(frame: pd.DataFrame, column: str, _params: Params) -> Result:
    return frame.drop(columns=[column]), 0, f"Removed the column {column}."


def _fill_value(series: pd.Series, strategy: str) -> Any:
    present = series.dropna()
    if present.empty:
        raise StepSkipped(f"{series.name} has no values to fill from")
    if strategy == "median":
        return float(present.median())
    if strategy == "mean":
        return float(present.mean())
    if strategy == "mode":
        return present.mode().iloc[0]
    return UNKNOWN


def _fill_missing(frame: pd.DataFrame, column: str, params: FillParams) -> Result:
    numeric_strategy = params.strategy in ("median", "mean")
    series = _numeric(frame, column) if numeric_strategy else frame[column]
    if not numeric_strategy and (
        pd.api.types.is_numeric_dtype(series) or pd.api.types.is_datetime64_any_dtype(series)
    ):
        raise StepSkipped(f"{column} is not a text column")
    value = _fill_value(series, params.strategy)
    count = int(series.isna().sum())
    data = frame.copy()
    data[column] = (
        series.astype("float64").fillna(value) if numeric_strategy else series.fillna(value)
    )
    shown = round_sig(value) if numeric_strategy else value
    label = {"median": "the median", "mean": "the average", "mode": "the most common value"}
    how = f"{label[params.strategy]} ({shown})" if params.strategy != "constant" else f'"{UNKNOWN}"'
    return data, count, f"Filled {count:,} missing values in {column} with {how}."


def _drop_missing_rows(frame: pd.DataFrame, column: str, _params: Params) -> Result:
    data = frame.dropna(subset=[column])
    count = len(frame) - len(data)
    return data, count, f"Removed {count:,} rows with no value in {column}."


def _convert_to_number(frame: pd.DataFrame, column: str, _params: Params) -> Result:
    series = frame[column]
    if pd.api.types.is_numeric_dtype(series):
        raise StepSkipped(f"{column} is already a number column")
    numbers = to_numeric(series).astype("float64")
    count = int((series.notna() & numbers.isna()).sum())
    data = frame.copy()
    data[column] = numbers
    return (
        data,
        count,
        f"Converted {column} to numbers; {count:,} values that were not numbers are now missing.",
    )


def _cap_outliers(frame: pd.DataFrame, column: str, params: CapParams) -> Result:
    series = _numeric(frame, column).astype("float64")
    q1, q3 = series.quantile([0.25, 0.75])
    low, high = q1 - params.k * (q3 - q1), q3 + params.k * (q3 - q1)
    capped = series.clip(lower=low, upper=high)
    count = int(((capped != series) & series.notna()).sum())  # NaN != NaN is not a change
    data = frame.copy()
    data[column] = capped
    return data, count, (f"Capped {count:,} extreme values in {column} to the range "
                         f"{round_sig(float(low))} to {round_sig(float(high))}.")  # fmt: skip


Operation = Callable[[pd.DataFrame, str, Any], Result]
# action -> (replay order, params model, function, needs a column)
OPERATIONS: dict[str, tuple[int, type[Params], Operation, bool]] = {
    "convert_to_number": (0, Params, _convert_to_number, True),
    "drop_duplicate_rows": (1, Params, _duplicates, False),
    "drop_column": (2, Params, _drop_column, True),
    "fill_missing": (3, FillParams, _fill_missing, True),
    "drop_missing_rows": (3, Params, _drop_missing_rows, True),
    "cap_outliers": (4, CapParams, _cap_outliers, True),
}


def _run_step(frame: pd.DataFrame, step: AppliedStep) -> Result:
    if step.action not in OPERATIONS:
        raise StepSkipped("this kind of fix is not supported")
    _order, model, operation, needs_column = OPERATIONS[step.action]
    if needs_column and (not step.column or step.column not in frame.columns):
        raise StepSkipped(f"the column {step.column} is no longer in the data")
    try:
        params = model.model_validate(step.params)
    except ValidationError as error:
        raise StepSkipped("its settings are not valid") from error
    return operation(frame, step.column or "", params)


def _refresh(columns: list[ColumnMeta], frame: pd.DataFrame, touched: set[str]) -> list[ColumnMeta]:
    """Column facts for the rest of the pipeline: removed columns go, changed ones are re-measured."""
    kept = []
    for meta in columns:
        if meta.name not in frame.columns:
            continue
        if meta.name in touched:
            series = frame[meta.name]
            dtype = "float" if pd.api.types.is_float_dtype(series) else meta.dtype
            missing = round(float(series.isna().mean() * 100), 2) if len(series) else 0.0
            meta = replace(meta, dtype=dtype, missing_pct=missing, n_unique=int(series.nunique()))
        kept.append(meta)
    return kept


def apply_steps(
    frame: pd.DataFrame, steps: list[AppliedStep], columns: list[ColumnMeta]
) -> tuple[pd.DataFrame, list[ColumnMeta], list[dict[str, Any]]]:
    """Replay approved fixes in a fixed order. Returns (working copy, column facts, log entries)."""
    data = frame.copy()
    log: list[dict[str, Any]] = []
    touched: set[str] = set()
    ordered = sorted(steps, key=lambda s: (OPERATIONS.get(s.action, (9,))[0], s.column or ""))
    for step in ordered:
        try:
            data, count, detail = _run_step(data, step)
        except StepSkipped as skipped:
            log.append({"action": "approved_fix_skipped", "column": step.column, "rows_affected": 0,
                        "detail": f"Skipped an approved fix: {skipped}."})  # fmt: skip
            continue
        touched.add(step.column or "")
        log.append({"action": f"approved_{step.action}", "column": step.column,
                    "rows_affected": count, "detail": f"Approved fix: {detail}"})  # fmt: skip
    return data.reset_index(drop=True), _refresh(columns, data, touched), log
