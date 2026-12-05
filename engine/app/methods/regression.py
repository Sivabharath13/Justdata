"""Linear (OLS) and logistic regression with statsmodels: coefficients, fit, VIF, residual checks."""

from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.outliers_influence import variance_inflation_factor

from app.charts import echarts
from app.methods.base import assumption, fmt, fmt_p, new_result, table

MAX_CATEGORY_LEVELS = 8


def _design(
    frame: pd.DataFrame, target: str, features: list[str]
) -> tuple[pd.DataFrame, pd.Series]:
    data = frame[[target, *features]].dropna()
    parts = []
    for column in features:
        series = data[column]
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            parts.append(series.astype("float64").rename(column))
        else:
            top = series.astype(str).value_counts().head(MAX_CATEGORY_LEVELS).index
            dummies = pd.get_dummies(series.astype(str).where(series.astype(str).isin(top), "other"),
                                     prefix=column, drop_first=True, dtype="float64")  # fmt: skip
            parts.append(dummies)
    x = pd.concat(parts, axis=1) if parts else pd.DataFrame(index=data.index)
    x = x.loc[:, x.std() > 0]
    return sm.add_constant(x, has_constant="add"), data[target]


def _coefficients(model: Any) -> pd.DataFrame:
    ci = model.conf_int()
    return pd.DataFrame({
        "term": model.params.index, "coef": model.params.values, "std_err": model.bse.values,
        "p_value": model.pvalues.values, "ci_low": ci[0].values, "ci_high": ci[1].values,
    })  # fmt: skip


def _vif(x: pd.DataFrame) -> pd.DataFrame | None:
    predictors = [c for c in x.columns if c != "const"]
    if len(predictors) < 2:
        return None
    values = x.to_numpy()
    rows = [
        {"term": c, "vif": variance_inflation_factor(values, x.columns.get_loc(c))}
        for c in predictors
    ]
    return pd.DataFrame(rows)


def _drivers(coefficients: pd.DataFrame, target: str) -> list[str]:
    significant = coefficients[(coefficients["term"] != "const") & (coefficients["p_value"] < 0.05)]
    significant = significant.reindex(significant["p_value"].sort_values().index).head(3)
    sentences = []
    for row in significant.itertuples():
        direction = "increases" if row.coef > 0 else "decreases"
        sentences.append(
            f"Each 1-unit increase in {row.term} {direction} {target} by {fmt(abs(row.coef))} "
            f"on average, holding the others fixed ({fmt_p(row.p_value)})."
        )
    return sentences


def linear_regression(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    target, features = params["target"], params["features"]
    x, y = _design(frame, target, features)
    y = y.astype("float64")
    result = new_result("linear_regression")
    if len(y) < len(x.columns) + 5:
        result["warnings"].append("Too few complete rows for this many predictors.")
        result["findings"].append(f"There are too few complete rows to model {target}.")
        return result
    model = sm.OLS(y, x).fit()
    coefficients = _coefficients(model)
    residuals = model.resid
    normal_p = float(stats.jarque_bera(residuals).pvalue) if len(residuals) > 7 else 1.0
    vif = _vif(x)
    max_vif = float(vif["vif"].max()) if vif is not None else 1.0
    result["metrics"] = {"r_squared": float(model.rsquared), "adj_r_squared": float(model.rsquared_adj),
                         "f_p_value": float(model.f_pvalue), "n": int(model.nobs),
                         "predictors": len(x.columns) - 1}  # fmt: skip
    result["assumptions"] = [
        assumption("normal_residuals", normal_p >= 0.05, f"Jarque-Bera {fmt_p(normal_p)}"),
        assumption("no_multicollinearity", max_vif < 10, f"Highest VIF = {fmt(max_vif, 2)} (should be < 10)"),
        assumption("enough_rows", model.nobs >= 10 * (len(x.columns) - 1),
                   f"{int(model.nobs)} rows for {len(x.columns) - 1} predictors (aim for 10 per predictor)"),
    ]  # fmt: skip
    result["tables"].append(table("Coefficients", coefficients))
    if vif is not None:
        result["tables"].append(table("Multicollinearity (VIF)", vif))
    fitted = model.fittedvalues
    result["charts"].append(echarts.scatter(
        f"Predicted vs actual {target}", np.column_stack([fitted, y]).round(4).tolist(),
        f"predicted {target}", f"actual {target}",
        fit_line=[[float(y.min()), float(y.min())], [float(y.max()), float(y.max())]]))  # fmt: skip
    numeric = [c for c in x.columns if c != "const" and c in frame.columns]
    if numeric:
        best = (
            coefficients[coefficients["term"].isin(numeric)].sort_values("p_value").iloc[0]["term"]
        )
        slope, intercept = np.polyfit(x[best], y, 1)
        xs = [float(x[best].min()), float(x[best].max())]
        result["charts"].append(echarts.scatter(
            f"{best} vs {target}", np.column_stack([x[best], y]).round(4).tolist(), best, target,
            fit_line=[[v, float(intercept + slope * v)] for v in xs]))  # fmt: skip
    result["findings"].append(
        f"The model explains {fmt(model.rsquared * 100)}% of the variation in {target} "
        f"(R² = {fmt(model.rsquared, 3)}, n = {fmt(int(model.nobs))})."
    )
    result["findings"] += _drivers(coefficients, target) or [
        f"No predictor has a statistically significant link to {target} (all p ≥ 0.05)."
    ]
    result["warnings"].append("Regression shows association, not proof of cause.")
    result["code"] = f"statsmodels.OLS(df['{target}'], sm.add_constant(X[{features!r}])).fit()"
    return result


def logistic_regression(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    target, features = params["target"], params["features"]
    x, y_raw = _design(frame, target, features)
    levels = sorted(y_raw.astype(str).unique())
    positive = params.get("positive") or (levels[-1] if len(levels) == 2 else None)
    result = new_result("logistic_regression")
    if positive is None or len(levels) != 2:
        result["warnings"].append(f"{target} must have exactly two values for logistic regression.")
        result["findings"].append(f"{target} does not have exactly two outcomes.")
        return result
    y = (y_raw.astype(str) == str(positive)).astype("float64")
    try:
        model = sm.Logit(y, x).fit(disp=False, maxiter=200)
    except (np.linalg.LinAlgError, ValueError):
        model = sm.Logit(y, x).fit_regularized(disp=False)
    coefficients = _coefficients(model)
    coefficients["odds_ratio"] = np.exp(coefficients["coef"])
    coefficients["odds_change_pct"] = (coefficients["odds_ratio"] - 1) * 100
    predicted = (model.predict(x) >= 0.5).astype(float)
    accuracy = float((predicted == y).mean())
    events = int(y.sum())
    result["metrics"] = {"pseudo_r_squared": float(getattr(model, "prsquared", np.nan)),
                         "accuracy": accuracy, "n": int(len(y)), "positive_rate": float(y.mean())}  # fmt: skip
    result["assumptions"] = [
        assumption("enough_events", min(events, len(y) - events) >= 10 * (len(x.columns) - 1),
                   f"{min(events, len(y) - events)} rows in the rarer outcome (aim for 10 per predictor)"),
    ]  # fmt: skip
    result["tables"].append(table(f"Coefficients (outcome: {target} = {positive})", coefficients))
    significant = coefficients[(coefficients["term"] != "const") & (coefficients["p_value"] < 0.05)]
    for row in significant.sort_values("p_value").head(3).itertuples():
        change = row.odds_change_pct
        result["findings"].append(
            f"Each 1-unit increase in {row.term} changes the odds of {target} = {positive} by "
            f"{fmt(change)}% (odds ratio {fmt(row.odds_ratio, 3)}, {fmt_p(row.p_value)})."
        )
    result["findings"].insert(0, f"The model classifies {fmt(accuracy * 100)}% of rows correctly "
                                 f"(n = {fmt(int(len(y)))}).")  # fmt: skip
    if significant.empty:
        result["findings"].append(f"No predictor has a statistically significant link to {target}.")
    result["charts"].append(echarts.bar(
        "Odds ratios", coefficients[coefficients["term"] != "const"]["term"].tolist(),
        {"odds ratio": coefficients[coefficients["term"] != "const"]["odds_ratio"].round(4).tolist()},
        horizontal=True))  # fmt: skip
    result["warnings"].append("Regression shows association, not proof of cause.")
    result["code"] = f"statsmodels.Logit(df['{target}'] == '{positive}', sm.add_constant(X)).fit()"
    return result


def correlation(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    x_name, y_name = params["features"][0], params["target"]
    data = frame[[x_name, y_name]].dropna().astype("float64")
    result = new_result("correlation")
    if len(data) < 5:
        result["warnings"].append("Need at least 5 complete rows for a correlation.")
        result["findings"].append(f"There are too few rows with both {x_name} and {y_name}.")
        return result
    x_values, y_values = data[x_name].to_numpy(), data[y_name].to_numpy()
    pearson = stats.pearsonr(x_values, y_values)
    spearman = stats.spearmanr(x_values, y_values)
    use_spearman = params.get("force_method") == "spearman_correlation"
    chosen = spearman if use_spearman else pearson
    name = "Spearman" if use_spearman else "Pearson"
    r_value, p_value = float(chosen.statistic), float(chosen.pvalue)
    result["method"] = "spearman_correlation" if use_spearman else "pearson_correlation"
    result["metrics"] = {"r": r_value, "p_value": p_value, "pearson_r": float(pearson.statistic),
                         "spearman_rho": float(spearman.statistic), "n": int(len(data))}  # fmt: skip
    slope, intercept = np.polyfit(data[x_name], data[y_name], 1)
    xs = [float(data[x_name].min()), float(data[x_name].max())]
    result["charts"].append(echarts.scatter(
        f"{x_name} vs {y_name}", data.round(4).to_numpy().tolist(), x_name, y_name,
        fit_line=[[v, float(intercept + slope * v)] for v in xs]))  # fmt: skip
    strength = abs(r_value)
    words = "very weak" if strength < 0.2 else "weak" if strength < 0.4 else "moderate" if strength < 0.6 \
        else "strong" if strength < 0.8 else "very strong"  # fmt: skip
    direction = "positive" if r_value > 0 else "negative"
    significance = (
        "statistically significant" if p_value < 0.05 else "not statistically significant"
    )
    result["findings"] += [
        f"{x_name} and {y_name} have a {words} {direction} relationship ({name} r = {fmt(r_value, 3)}, "
        f"n = {fmt(int(len(data)))}).",
        f"The relationship is {significance} ({fmt_p(p_value)}).",
    ]
    result["assumptions"].append(assumption(
        "linear_and_outlier_free", abs(float(pearson.statistic) - float(spearman.statistic)) < 0.15,
        "Pearson and Spearman agree within 0.15" if abs(float(pearson.statistic) - float(spearman.statistic))
        < 0.15 else "Pearson and Spearman differ: the link may be non-linear or driven by outliers"))  # fmt: skip
    result["warnings"].append("Correlation is not causation.")
    result["code"] = f"scipy.stats.pearsonr(df['{x_name}'], df['{y_name}'])"
    return result
