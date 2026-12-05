"""Group comparisons: Welch t-test / Mann-Whitney, ANOVA / Kruskal-Wallis, chi-square. Effect sizes."""

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from app.charts import echarts
from app.methods.base import assumption, fmt, fmt_p, new_result, table

ALPHA = 0.05
MAX_GROUPS = 12


def _groups(frame: pd.DataFrame, target: str, group: str) -> dict[str, np.ndarray]:
    data = frame[[target, group]].dropna()
    top = data[group].value_counts().head(MAX_GROUPS).index
    return {
        str(name): values[target].astype("float64").to_numpy()
        for name, values in data[data[group].isin(top)].groupby(group)
        if len(values) >= 2
    }


def _normal_enough(samples: dict[str, np.ndarray]) -> tuple[bool, str]:
    checks = []
    for name, values in samples.items():
        if len(values) >= 30:
            continue  # central limit theorem covers larger groups
        if len(values) >= 3 and np.ptp(values) > 0:
            p_value = stats.shapiro(values).pvalue
            checks.append((name, p_value))
    failed = [name for name, p_value in checks if p_value < ALPHA]
    if failed:
        return (
            False,
            f"Small groups look non-normal (Shapiro-Wilk p < 0.05): {', '.join(failed[:5])}.",
        )
    return True, "Groups are large (n ≥ 30) or pass Shapiro-Wilk."


def _summary_table(samples: dict[str, np.ndarray], target: str, group: str) -> dict[str, Any]:
    rows = [{group: name, "n": len(v), "mean": v.mean(), "median": np.median(v), "std": v.std(ddof=1)}
            for name, v in samples.items()]  # fmt: skip
    return table(f"{target} by {group}", pd.DataFrame(rows).sort_values("mean", ascending=False))


def _box_chart(samples: dict[str, np.ndarray], target: str, group: str) -> dict[str, Any]:
    names = list(samples)
    boxes = [np.percentile(samples[n], [0, 25, 50, 75, 100]).round(4).tolist() for n in names]
    return echarts.boxplot(f"{target} by {group}", names, boxes, target)


def compare_numeric(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    target, group = params["target"], params["group"]
    samples = _groups(frame, target, group)
    if len(samples) < 2:
        result = new_result("comparison_not_possible")
        result["warnings"].append(
            f"Need at least two {group} groups with 2+ rows each to compare {target}."
        )
        result["findings"].append(
            f"There are not enough rows per {group} group to test a difference in {target}."
        )
        return result
    normal, normal_detail = _normal_enough(samples)
    force = params.get("force_method")
    if len(samples) == 2:
        return _two_groups(samples, target, group, normal, normal_detail, force)
    return _many_groups(samples, target, group, normal, normal_detail, force)


def _two_groups(samples: dict[str, np.ndarray], target: str, group: str, normal: bool,
                normal_detail: str, force: str | None) -> dict[str, Any]:  # fmt: skip
    (name_a, a), (name_b, b) = samples.items()
    use_parametric = force in ("t_test", "welch_t_test") or (normal and force != "mann_whitney")
    if use_parametric:
        test = stats.ttest_ind(a, b, equal_var=False)
        method, statistic = "welch_t_test", float(test.statistic)
        pooled = np.sqrt(
            ((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2)
        )
        effect, effect_name = (float((a.mean() - b.mean()) / pooled) if pooled else 0.0), "cohens_d"
        code = f"scipy.stats.ttest_ind(a, b, equal_var=False)  # Welch, {target} by {group}"
    else:
        test = stats.mannwhitneyu(a, b, alternative="two-sided")
        method, statistic = "mann_whitney", float(test.statistic)
        effect, effect_name = float(1 - 2 * statistic / (len(a) * len(b))), "rank_biserial"
        code = f"scipy.stats.mannwhitneyu(a, b, alternative='two-sided')  # {target} by {group}"
    p_value = float(test.pvalue)
    result = new_result(method)
    result["metrics"] = {"p_value": p_value, "statistic": statistic, effect_name: effect,
                         f"mean_{name_a}": float(a.mean()), f"mean_{name_b}": float(b.mean()),
                         "n": int(len(a) + len(b))}  # fmt: skip
    result["assumptions"] = [
        assumption("independent_groups", True, "Assumed: each row belongs to one group."),
        assumption("normality", normal, normal_detail),
    ]
    result["tables"].append(_summary_table(samples, target, group))
    result["charts"].append(_box_chart(samples, target, group))
    higher, lower = (name_a, name_b) if a.mean() >= b.mean() else (name_b, name_a)
    difference = abs(float(a.mean() - b.mean()))
    verdict = "is" if p_value < ALPHA else "is not"
    result["findings"] += [
        f"Average {target} is {fmt(float(samples[higher].mean()))} for {higher} and "
        f"{fmt(float(samples[lower].mean()))} for {lower} (difference {fmt(difference)}).",
        f"The difference {verdict} statistically significant ({fmt_p(p_value)}, "
        f"{method.replace('_', ' ')}).",
        f"Effect size ({effect_name.replace('_', ' ')}) is {fmt(effect, 2)}: {_effect_words(effect)}.",
    ]
    result["warnings"].append("A significant difference shows association, not proof of cause.")
    result["code"] = code
    return result


def _many_groups(samples: dict[str, np.ndarray], target: str, group: str, normal: bool,
                 normal_detail: str, force: str | None) -> dict[str, Any]:  # fmt: skip
    values = list(samples.values())
    use_parametric = force == "anova" or (normal and force != "kruskal_wallis")
    if use_parametric:
        test = stats.f_oneway(*values)
        method = "anova"
        grand = np.concatenate(values)
        between = sum(len(v) * (v.mean() - grand.mean()) ** 2 for v in values)
        total = ((grand - grand.mean()) ** 2).sum()
        effect, effect_name = (float(between / total) if total else 0.0), "eta_squared"
        code = f"scipy.stats.f_oneway(*groups)  # one-way ANOVA, {target} by {group}"
    else:
        test = stats.kruskal(*values)
        method = "kruskal_wallis"
        n = sum(len(v) for v in values)
        effect, effect_name = (
            float((test.statistic - len(values) + 1) / (n - len(values))),
            "epsilon_squared",
        )
        code = f"scipy.stats.kruskal(*groups)  # {target} by {group}"
    p_value = float(test.pvalue)
    result = new_result(method)
    result["metrics"] = {"p_value": p_value, "statistic": float(test.statistic), effect_name: effect,
                         "groups": len(values), "n": int(sum(len(v) for v in values))}  # fmt: skip
    result["assumptions"] = [
        assumption("independent_groups", True, "Assumed: each row belongs to one group."),
        assumption("normality", normal, normal_detail),
    ]
    if use_parametric:
        levene = stats.levene(*values)
        result["assumptions"].append(assumption(
            "equal_variances", levene.pvalue >= ALPHA, f"Levene {fmt_p(float(levene.pvalue))}"))  # fmt: skip
    result["tables"].append(_summary_table(samples, target, group))
    result["charts"].append(_box_chart(samples, target, group))
    means = {name: float(v.mean()) for name, v in samples.items()}
    top, bottom = max(means, key=means.get), min(means, key=means.get)
    result["metrics"].update({"highest_mean": means[top], "lowest_mean": means[bottom]})
    verdict = "differs" if p_value < ALPHA else "does not differ significantly"
    result["findings"] += [
        f"Average {target} {verdict} across the {len(values)} {group} groups "
        f"({fmt_p(p_value)}, {method.replace('_', ' ')}).",
        f"Highest: {top} ({fmt(means[top])}); lowest: {bottom} ({fmt(means[bottom])}).",
        f"Effect size ({effect_name.replace('_', ' ')}) is {fmt(effect, 2)}.",
    ]
    result["warnings"].append(
        "This test says groups differ, not which pairs differ; compare pairs next."
    )
    result["code"] = code
    return result


def compare_categorical(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    target, group = params["target"], params["group"]
    data = frame[[target, group]].dropna()
    crosstab = pd.crosstab(data[group], data[target])
    crosstab = crosstab.loc[crosstab.sum(axis=1).nlargest(MAX_GROUPS).index,
                            crosstab.sum(axis=0).nlargest(MAX_GROUPS).index]  # fmt: skip
    result = new_result("chi_square")
    if crosstab.shape[0] < 2 or crosstab.shape[1] < 2:
        result["warnings"].append("Need at least two values in each column for a chi-square test.")
        result["findings"].append(
            f"{target} and {group} do not have enough distinct values to test."
        )
        return result
    chi2, p_value, dof, expected = stats.chi2_contingency(crosstab)
    n = int(crosstab.to_numpy().sum())
    cramers_v = float(np.sqrt(chi2 / (n * (min(crosstab.shape) - 1))))
    low_expected = float((expected < 5).mean())
    result["metrics"] = {"p_value": float(p_value), "chi2": float(chi2), "dof": int(dof),
                         "cramers_v": cramers_v, "n": n}  # fmt: skip
    result["assumptions"] = [assumption(
        "expected_counts", low_expected <= 0.2,
        f"{low_expected:.0%} of cells have expected count < 5 (should be ≤ 20%).")]  # fmt: skip
    shares = (crosstab.div(crosstab.sum(axis=1), axis=0) * 100).round(1)
    result["tables"].append(table(f"{target} by {group} (row %)", shares.reset_index()))
    result["tables"].append(table(f"{target} by {group} (counts)", crosstab.reset_index()))
    result["charts"].append(echarts.bar(
        f"{target} mix by {group} (%)", shares.index.tolist(),
        {str(column): shares[column].tolist() for column in shares.columns}, group, "% of rows"))  # fmt: skip
    verdict = "is" if p_value < ALPHA else "is no clear"
    result["findings"] += [
        f"There {verdict} association between {group} and {target} (chi-square {fmt_p(float(p_value))}).",
        f"Strength (Cramér's V) is {fmt(cramers_v, 2)}: {_effect_words(cramers_v * 2)}.",
    ]
    result["code"] = f"scipy.stats.chi2_contingency(pd.crosstab(df['{group}'], df['{target}']))"
    return result


def _effect_words(effect: float) -> str:
    size = abs(effect)
    return (
        "negligible"
        if size < 0.2
        else "small" if size < 0.5 else "medium" if size < 0.8 else "large"
    )
