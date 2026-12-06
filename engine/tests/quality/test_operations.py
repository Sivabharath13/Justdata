"""Approved fixes on hand-checked frames; the input frame is never changed."""

import pandas as pd
import pytest

from app.jobs.analyze import analyse
from app.quality.operations import apply_steps
from app.repository import AppliedStep, ColumnMeta


def _meta(frame: pd.DataFrame) -> list[ColumnMeta]:
    dtypes = {"price": "float", "region": "text", "score": "text", "notes": "text"}
    return [
        ColumnMeta(name, name, dtypes.get(name, "text"), None, int(frame[name].nunique()),
                   round(float(frame[name].isna().mean() * 100), 2))  # fmt: skip
        for name in frame.columns
    ]


@pytest.fixture
def frame() -> pd.DataFrame:
    return pd.DataFrame({
        "price": [1.0, 2.0, 3.0, None, 100.0, 2.0],
        "region": pd.Series(["N", None, "S", "S", "N", None], dtype="string"),
        "score": pd.Series(["1", "2", "x", "4", "5", "n/a"], dtype="string"),
    })  # fmt: skip


def _apply(
    frame: pd.DataFrame, *steps: AppliedStep
) -> tuple[pd.DataFrame, list[ColumnMeta], list[dict]]:
    return apply_steps(frame, list(steps), _meta(frame))


def test_fill_median_and_the_original_is_untouched(frame: pd.DataFrame) -> None:
    before = frame.copy()
    data, _, log = _apply(frame, AppliedStep("fill_missing", "price", {"strategy": "median"}))
    assert data["price"].tolist() == [1.0, 2.0, 3.0, 2.0, 100.0, 2.0]  # median of 1,2,3,100,2 = 2
    assert log == [{"action": "approved_fill_missing", "column": "price", "rows_affected": 1,
                    "detail": "Approved fix: Filled 1 missing values in price with the median (2.0)."}]  # fmt: skip
    pd.testing.assert_frame_equal(frame, before)


def test_fill_text_with_unknown_and_mode(frame: pd.DataFrame) -> None:
    data, _, _ = _apply(frame, AppliedStep("fill_missing", "region", {"strategy": "constant"}))
    assert data["region"].tolist() == ["N", "Unknown", "S", "S", "N", "Unknown"]
    data, _, log = _apply(frame, AppliedStep("fill_missing", "region", {"strategy": "mode"}))
    assert log[0]["rows_affected"] == 2 and data["region"].isna().sum() == 0


def test_cap_outliers_uses_iqr_fences(frame: pd.DataFrame) -> None:
    # non-null 1,2,3,100,2: q1 = 2, q3 = 3, iqr = 1 -> fences 0.5 and 4.5
    data, _, log = _apply(frame, AppliedStep("cap_outliers", "price", {"k": 1.5}))
    assert data["price"].tolist()[4] == 4.5
    assert log[0]["rows_affected"] == 1


def test_convert_to_number_counts_lost_text(frame: pd.DataFrame) -> None:
    data, columns, log = _apply(frame, AppliedStep("convert_to_number", "score"))
    assert data["score"].tolist()[:2] == [1.0, 2.0]
    assert log[0]["rows_affected"] == 2  # "x" and "n/a"
    assert {c.name: c.dtype for c in columns}["score"] == "float"


def test_drop_rows_drop_column_and_duplicates(frame: pd.DataFrame) -> None:
    doubled = pd.concat([frame, frame.head(2)], ignore_index=True)
    data, columns, log = _apply(
        doubled,
        AppliedStep("drop_missing_rows", "region"),
        AppliedStep("drop_column", "score"),
        AppliedStep("drop_duplicate_rows", None),
    )
    assert [entry["rows_affected"] for entry in log] == [2, 0, 2]  # duplicates, column, rows
    assert list(data.columns) == ["price", "region"] and len(data) == 4
    assert "score" not in [c.name for c in columns]


def test_fixed_order_whatever_the_click_order(frame: pd.DataFrame) -> None:
    steps = [AppliedStep("fill_missing", "score", {"strategy": "median"}),
             AppliedStep("convert_to_number", "score")]  # fmt: skip
    data, _, log = apply_steps(frame, steps, _meta(frame))
    assert [entry["action"] for entry in log] == [
        "approved_convert_to_number",
        "approved_fill_missing",
    ]
    assert data["score"].isna().sum() == 0


@pytest.mark.parametrize(
    "step",
    [
        AppliedStep("fill_missing", "gone", {"strategy": "median"}),  # column not there
        AppliedStep("fill_missing", "region", {"strategy": "median"}),  # text column
        AppliedStep("fill_missing", "price", {"strategy": "constant"}),  # number column
        AppliedStep("fill_missing", "price", {"strategy": "zero"}),  # bad params
        AppliedStep("cap_outliers", "price", {"k": 99}),  # out of bounds
        AppliedStep("cap_outliers", "price", {"k": 1.5, "sql": "DROP"}),  # extra params
        AppliedStep("delete_everything", "price"),  # not whitelisted
        AppliedStep("unknown", "price"),  # chosen option missing from the stored list
    ],
)
def test_invalid_steps_are_skipped_and_logged(frame: pd.DataFrame, step: AppliedStep) -> None:
    data, _, log = _apply(frame, step)
    pd.testing.assert_frame_equal(data, frame)
    assert log[0]["action"] == "approved_fix_skipped" and log[0]["rows_affected"] == 0


def test_a_column_dropped_earlier_skips_later_fixes(frame: pd.DataFrame) -> None:
    _, _, log = _apply(frame, AppliedStep("drop_column", "price"),
                       AppliedStep("fill_missing", "price", {"strategy": "mean"}))  # fmt: skip
    assert [entry["action"] for entry in log] == ["approved_drop_column", "approved_fix_skipped"]


def test_no_steps_is_a_no_op(frame: pd.DataFrame) -> None:
    data, columns, log = _apply(frame)
    pd.testing.assert_frame_equal(data, frame)
    assert log == [] and len(columns) == 3


def test_analysis_runs_on_the_fixed_working_copy() -> None:
    frame = pd.DataFrame({
        "region": pd.Series(["North", "South"] * 10, dtype="string"),
        "revenue": pd.Series([str(10 + i * 3 % 7) for i in range(18)] + ["?", "-"], dtype="string"),
    })  # fmt: skip
    columns = [ColumnMeta("region", "region", "text", "category", 2, 0.0),
               ColumnMeta("revenue", "revenue", "text", None, 9, 0.0)]  # fmt: skip
    data, columns, fixes = apply_steps(
        frame, [AppliedStep("convert_to_number", "revenue")], columns
    )
    output = analyse(data, columns, "What is the total revenue by region?", lambda _p, _m: None)
    assert fixes[0]["rows_affected"] == 2
    assert output["plan"]["target_column"] == "revenue"
