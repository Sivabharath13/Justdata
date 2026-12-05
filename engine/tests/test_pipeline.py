"""End-to-end analyse(): question -> validated plan -> result -> grounded report."""

import numpy as np
import pandas as pd
import pytest

from app.jobs.analyze import analyse
from app.report.narrative import grounding_check
from tests.helpers import typed_with_meta

RNG = np.random.default_rng(3)


@pytest.fixture
def sales() -> pd.DataFrame:
    rows = 40
    price = RNG.uniform(5, 50, rows).round(2)
    return pd.DataFrame({
        "order_date": pd.date_range("2024-01-01", periods=rows, freq="W").strftime("%Y-%m-%d"),
        "region": RNG.choice(["North", "South", "East"], rows),
        "price": price,
        "visits": RNG.integers(1, 30, rows),
        "revenue": (price * 3 + RNG.normal(0, 5, rows)).round(2),
        "returned": RNG.choice(["yes", "no"], rows),
    }).astype(str)  # fmt: skip


def _run(frame: pd.DataFrame, question: str) -> dict:
    typed, meta = typed_with_meta(frame)
    return analyse(typed, meta, question, lambda _p, _m: None)


@pytest.mark.parametrize(
    ("question", "method"),
    [
        ("Give me an overview", "descriptive"),
        ("Is revenue different between regions?", "group_comparison"),
        ("What drives revenue?", "linear_regression"),
        ("What drives returned?", "logistic_regression"),
        ("Forecast revenue for the next 3 months", "forecast"),
    ],
)
def test_question_picks_method(sales: pd.DataFrame, question: str, method: str) -> None:
    output = _run(sales, question)
    assert output["plan"]["chosen_method"] == method
    assert output["report"]["summary"]
    assert set(output) == {"plan", "cleaning", "result", "charts", "report"}


def test_unsuitable_user_method_is_switched(sales: pd.DataFrame) -> None:
    output = _run(sales, "Use linear regression to explain returned")
    assert output["plan"]["verdict"] == "not_suitable"
    assert output["plan"]["chosen_method"] == "logistic_regression"


def test_cleaning_log_keeps_row_counts(sales: pd.DataFrame) -> None:
    output = _run(sales, "What drives revenue?")
    assert output["cleaning"][0] == {
        "action": "load",
        "rows_affected": 40,
        "detail": "Loaded a working copy; the uploaded data stays unchanged.",
    }


def test_grounding_drops_invented_numbers() -> None:
    kept, passed = grounding_check(["Mean is 12.35.", "Growth was 87%."], {"mean": 12.3456})
    assert kept == ["Mean is 12.35."]
    assert passed is False
