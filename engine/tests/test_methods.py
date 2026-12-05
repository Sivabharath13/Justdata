"""Statistical methods checked against scipy / numpy reference values."""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from app.methods.clustering import run_clustering
from app.methods.forecast import run_forecast
from app.methods.hypothesis import compare_categorical, compare_numeric
from app.methods.regression import correlation, linear_regression

RNG = np.random.default_rng(7)


def test_welch_t_test_matches_scipy() -> None:
    a, b = RNG.normal(10, 2, 30), RNG.normal(12, 3, 30)
    frame = pd.DataFrame({"value": np.r_[a, b], "arm": ["a"] * 30 + ["b"] * 30})
    result = compare_numeric(
        frame, {"target": "value", "group": "arm", "force_method": "welch_t_test"}
    )
    expected = stats.ttest_ind(a, b, equal_var=False)
    assert result["method"] == "welch_t_test"
    assert result["metrics"]["p_value"] == pytest.approx(expected.pvalue)


def test_anova_matches_scipy() -> None:
    groups = [RNG.normal(m, 1, 20) for m in (1, 2, 3)]
    frame = pd.DataFrame({"value": np.concatenate(groups), "g": np.repeat(["x", "y", "z"], 20)})
    result = compare_numeric(frame, {"target": "value", "group": "g", "force_method": "anova"})
    assert result["metrics"]["p_value"] == pytest.approx(stats.f_oneway(*groups).pvalue)
    assert result["metrics"]["highest_mean"] == pytest.approx(groups[2].mean())


def test_chi_square_matches_scipy() -> None:
    frame = pd.DataFrame(
        {"a": ["x"] * 30 + ["y"] * 30, "b": ["p"] * 20 + ["q"] * 10 + ["p"] * 8 + ["q"] * 22}
    )
    result = compare_categorical(frame, {"target": "b", "group": "a"})
    chi2, p_value, _dof, _exp = stats.chi2_contingency(pd.crosstab(frame["a"], frame["b"]))
    assert result["metrics"]["chi2"] == pytest.approx(chi2)
    assert result["metrics"]["p_value"] == pytest.approx(p_value)


def test_linear_regression_recovers_coefficients() -> None:
    x = RNG.normal(0, 1, 40)
    frame = pd.DataFrame({"x": x, "y": 3 + 2 * x + RNG.normal(0, 0.01, 40)})
    result = linear_regression(frame, {"target": "y", "features": ["x"]})
    coefficients = dict((row[0], row[1]) for row in result["tables"][0]["rows"])
    assert coefficients["x"] == pytest.approx(2, abs=0.01)
    assert result["metrics"]["r_squared"] > 0.99


def test_pearson_correlation_matches_scipy() -> None:
    x = RNG.normal(0, 1, 30)
    y = x + RNG.normal(0, 1, 30)
    frame = pd.DataFrame({"x": x, "y": y})
    result = correlation(
        frame, {"target": "y", "features": ["x"], "force_method": "pearson_correlation"}
    )
    assert result["metrics"]["pearson_r"] == pytest.approx(stats.pearsonr(x, y).statistic)


def test_clustering_finds_two_separated_groups() -> None:
    points = np.r_[RNG.normal(0, 0.1, (15, 2)), RNG.normal(5, 0.1, (15, 2))]
    result = run_clustering(pd.DataFrame(points, columns=["a", "b"]), {"features": ["a", "b"]})
    assert result["metrics"]["segments"] == 2


def test_forecast_never_negative_for_falling_sales() -> None:
    dates = pd.date_range("2024-01-01", periods=12, freq="MS")
    frame = pd.DataFrame({"date": dates, "sales": np.linspace(1200, 50, 12)})
    result = run_forecast(frame, {"target": "sales", "date": "date", "horizon": 6, "freq": "MS"})
    forecast_rows = result["tables"][0]["rows"]
    assert len(forecast_rows) == 6
    assert all(row[1] >= 0 for row in forecast_rows)


def test_forecast_refuses_short_history() -> None:
    frame = pd.DataFrame(
        {"date": pd.date_range("2024-01-01", periods=3, freq="MS"), "sales": [1, 2, 3]}
    )
    result = run_forecast(frame, {"target": "sales", "date": "date", "freq": "MS"})
    assert not result["tables"]
    assert result["assumptions"][0]["passed"] is False
