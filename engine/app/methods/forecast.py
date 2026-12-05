"""Time-series forecast: regular frequency, seasonality only with 2+ cycles, backtest error, intervals."""

import warnings
from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.charts import echarts
from app.methods.base import assumption, fmt, new_result, table

SEASON = {"D": 7, "W": 52, "MS": 12, "QS": 4}
LABEL = {"D": "day", "W": "week", "MS": "month", "QS": "quarter"}
MIN_POINTS = 8


def _frequency(index: pd.DatetimeIndex) -> str:
    span = (index.max() - index.min()).days
    if span <= 120:
        return "D"
    if span <= 3 * 365:
        return "W" if len(index) / max(span / 7, 1) > 0.8 else "MS"
    return "MS"


def _fit(series: pd.Series, seasonal_periods: int | None, allow_trend: bool = True) -> Any:
    trend = "add" if allow_trend and len(series) >= 10 else None
    model = ExponentialSmoothing(
        series, trend=trend, damped_trend=trend is not None,
        seasonal="add" if seasonal_periods else None, seasonal_periods=seasonal_periods,
        initialization_method="estimated",
    )  # fmt: skip
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return model.fit(optimized=True)


def run_forecast(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    target, date = params["target"], params["date"]
    data = frame[[date, target]].dropna().set_index(date).sort_index()
    result = new_result("exponential_smoothing_forecast")
    if data.empty:
        result["warnings"].append("No rows have both a date and a value.")
        result["findings"].append("There is no dated data to forecast.")
        return result
    freq = params.get("freq") or _frequency(data.index)
    series = (
        data[target]
        .astype("float64")
        .resample(freq)
        .sum(min_count=1)
        .interpolate(limit_direction="both")
    )
    label = LABEL[freq]
    if len(series) < MIN_POINTS:
        result["warnings"].append(
            f"Only {len(series)} {label}s of history; at least {MIN_POINTS} are needed."
        )
        result["findings"].append(
            f"There are only {len(series)} {label}s of {target} history, which is too little to forecast "
            "reliably. Add more history and try again."
        )
        result["assumptions"].append(
            assumption("enough_history", False, f"{len(series)} < {MIN_POINTS}")
        )
        return result

    season = SEASON[freq]
    has_two_cycles = len(series) >= 2 * season
    seasonal_periods = season if has_two_cycles else None
    horizon = int(params.get("horizon") or min(season, 12))

    holdout = max(2, min(horizon, len(series) // 5))
    backtest = _fit(
        series.iloc[:-holdout], seasonal_periods if len(series) - holdout >= 2 * season else None
    )
    predicted = backtest.forecast(holdout)
    actual = series.iloc[-holdout:]
    mape = float(np.mean(np.abs((actual.values - predicted.values) / np.where(actual.values == 0, np.nan,
                                                                              actual.values))) * 100)  # fmt: skip
    model = _fit(series, seasonal_periods)
    future = model.forecast(horizon)
    if (series >= 0).all() and (future < 0).any():
        # A falling trend projected below zero for a never-negative measure: use the level instead.
        model = _fit(series, seasonal_periods, allow_trend=False)
        future = model.forecast(horizon)
        result["warnings"].append(
            "The downward trend would go below zero, so the forecast holds the recent level."
        )
    spread = float(np.std(model.resid, ddof=1)) * 1.96
    steps = np.sqrt(np.arange(1, horizon + 1))
    lower, upper = future - spread * steps, future + spread * steps
    if (
        series >= 0
    ).all():  # a measure that is never negative (sales, visits) cannot be forecast below 0
        future, lower, upper = future.clip(lower=0), lower.clip(lower=0), upper.clip(lower=0)

    result["metrics"] = {"history_points": int(len(series)), "horizon": horizon,
                         "backtest_mape_pct": None if np.isnan(mape) else mape,
                         "seasonal": bool(seasonal_periods), f"next_{label}": float(future.iloc[0]),
                         "forecast_total": float(future.sum())}  # fmt: skip
    result["assumptions"] = [
        assumption("enough_history", True, f"{len(series)} {label}s of history"),
        assumption("seasonality_estimable", has_two_cycles,
                   f"{'Seasonal' if has_two_cycles else 'No seasonal'} pattern used "
                   f"(needs 2 × {season} {label}s, have {len(series)})"),
    ]  # fmt: skip
    output = pd.DataFrame({label: future.index.date.astype(str), "forecast": future.values,
                           "lower_95": lower.values, "upper_95": upper.values})  # fmt: skip
    result["tables"].append(table(f"Forecast of {target}", output))
    x_values = [d.date().isoformat() for d in series.index] + output[label].tolist()
    pad = [None] * len(series)
    result["charts"].append(echarts.line(
        f"{target}: history and forecast", x_values,
        {"history": [*series.round(4).tolist(), *[None] * horizon],
         "forecast": [*pad[:-1], float(series.iloc[-1]), *future.round(4).tolist()],
         "lower 95%": [*pad, *lower.round(4).tolist()], "upper 95%": [*pad, *upper.round(4).tolist()]},
        label, target, dashed=("lower 95%", "upper 95%")))  # fmt: skip
    total = float(future.sum())
    result["findings"] += [
        f"Forecast for the next {horizon} {label}s: {target} totals about {fmt(total)}, starting at "
        f"{fmt(float(future.iloc[0]))} next {label}.",
        (
            f"In a backtest on the last {holdout} {label}s the forecast was off by {fmt(mape)}% on average."
            if not np.isnan(mape)
            else "The backtest error could not be computed (zeros in recent history)."
        ),
    ]
    if not np.isnan(mape) and mape > 50:
        result["warnings"].append(
            "Low reliability: recent forecasts were off by more than half. Treat these numbers as rough."
        )
    if not has_two_cycles:
        result["warnings"].append(
            f"Less than two full seasonal cycles ({2 * season} {label}s), so seasonality is not modelled."
        )
    result["warnings"].append(
        "Forecasts assume the past pattern continues; intervals widen with distance."
    )
    result["code"] = (
        f"ExponentialSmoothing(series, trend='add', damped_trend=True, seasonal="
        f"{'add' if seasonal_periods else None!r}, seasonal_periods={seasonal_periods}).fit().forecast({horizon})"
    )
    return result
