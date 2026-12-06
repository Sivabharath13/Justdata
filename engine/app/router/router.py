"""Intent -> plan: choose the technique, validate the user's chosen method against the data.

Verdicts: suitable | caveats | not_suitable, each with a plain reason and an alternative.
"""

from dataclasses import dataclass, field
from typing import Any

from app.intent.parser import Intent, is_binary, is_category, is_numeric
from app.repository import ColumnMeta

MIN_ROWS = {"regression": 20, "compare": 6, "forecast": 8, "segment": 20, "themes": 15}
MAX_FEATURES = 10
NAMES = {
    "descriptive": "descriptive summary", "group_comparison": "group comparison test",
    "welch_t_test": "Welch t-test", "mann_whitney": "Mann-Whitney U test", "anova": "one-way ANOVA",
    "kruskal_wallis": "Kruskal-Wallis test", "chi_square": "chi-square test",
    "linear_regression": "linear regression", "logistic_regression": "logistic regression",
    "pearson_correlation": "Pearson correlation", "spearman_correlation": "Spearman correlation",
    "forecast": "time-series forecast", "kmeans_clustering": "k-means clustering",
    "thematic_analysis": "thematic analysis",
}  # fmt: skip


@dataclass
class Plan:
    goal: str
    chosen_method: str
    verdict: str
    reason: str
    params: dict[str, Any]
    user_method: str | None = None
    alternative: str | None = None
    target_column: str | None = None
    steps: list[str] = field(default_factory=list)
    columns_used: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "goal": self.goal, "chosen_method": self.chosen_method, "verdict": self.verdict,
            "reason": self.reason, "params": self.params, "user_method": self.user_method,
            "target_column": self.target_column, "steps": self.steps, "alternative": self.alternative,
        }  # fmt: skip


def _default_numeric(columns: list[ColumnMeta], exclude: set[str]) -> list[str]:
    money = [
        c.name
        for c in columns
        if is_numeric(c) and c.semantic_type == "money" and c.name not in exclude
    ]
    rest = [
        c.name
        for c in columns
        if is_numeric(c) and c.semantic_type != "money" and c.name not in exclude
    ]
    return money + rest


def _auto_method(intent: Intent, meta: dict[str, ColumnMeta]) -> str:
    target = meta.get(intent.target) if intent.target else None
    if intent.goal == "compare":
        if target is not None and is_numeric(target):
            return "group_comparison"
        return "chi_square"
    if intent.goal == "relationship":
        if target is not None and not is_numeric(target):
            if is_binary(target) and (intent.features or not intent.group):
                return "logistic_regression"
            return "chi_square" if intent.group else "logistic_regression"
        numeric_features = [f for f in intent.features if is_numeric(meta[f])]
        if len(intent.features) == 1 and numeric_features:
            return "pearson_correlation"
        if not numeric_features and intent.group:
            return "group_comparison"
        return "linear_regression"
    return {
        "forecast": "forecast",
        "segment": "kmeans_clustering",
        "themes": "thematic_analysis",
    }.get(intent.goal, "descriptive")


def _fill_defaults(intent: Intent, columns: list[ColumnMeta], meta: dict[str, ColumnMeta]) -> None:
    """Pick sensible columns when the question did not name them."""
    if intent.goal in ("compare", "relationship", "forecast") and intent.target is None:
        defaults = _default_numeric(columns, {intent.group or ""})
        intent.target = defaults[0] if defaults else None
    if intent.goal == "compare" and intent.group is None:
        groups = [c.name for c in columns if is_category(c) and c.name != intent.target]
        intent.group = groups[0] if groups else None
    if intent.goal == "relationship" and not intent.features:
        intent.features = _default_numeric(columns, {intent.target or ""})[:MAX_FEATURES]
        if intent.group and intent.group not in intent.features:
            intent.features.append(intent.group)
    if intent.goal == "segment" and len([f for f in intent.features if is_numeric(meta[f])]) < 2:
        intent.features = _default_numeric(columns, set())[:MAX_FEATURES]
    if intent.goal == "forecast" and intent.date is None:
        dates = [c.name for c in columns if c.dtype == "date"]
        intent.date = dates[0] if dates else None


def check_method(method: str, intent: Intent, meta: dict[str, ColumnMeta], rows: int,
           groups: int | None) -> tuple[bool, str]:  # fmt: skip
    """Can `method` run on this data? Returns (ok, reason)."""
    target = meta.get(intent.target) if intent.target else None
    group = meta.get(intent.group) if intent.group else None
    numeric_features = [f for f in intent.features if is_numeric(meta[f])]
    if method in ("welch_t_test", "mann_whitney", "anova", "kruskal_wallis", "group_comparison"):
        if target is None or not is_numeric(target):
            return False, "needs a numeric measure to compare"
        if group is None:
            return False, "needs a column that splits rows into groups"
        if method in ("welch_t_test", "mann_whitney") and groups is not None and groups != 2:
            return False, f"compares exactly two groups, but {group.name} has {groups}"
        if method in ("anova", "kruskal_wallis") and groups is not None and groups < 3:
            return False, f"is for three or more groups, but {group.name} has {groups}"
        return rows >= MIN_ROWS["compare"], f"needs at least {MIN_ROWS['compare']} rows"
    if method == "chi_square":
        ok = target is not None and group is not None and is_category(target) and is_category(group)
        return ok, "needs two category columns"
    if method == "linear_regression":
        if target is not None and is_binary(target):
            return False, f"needs a numeric outcome, but {target.name} has only two values (yes/no)"
        if target is None or not is_numeric(target):
            return False, "needs a numeric outcome"
        if not intent.features:
            return False, "needs at least one predictor column"
        return rows >= MIN_ROWS["regression"], f"needs at least {MIN_ROWS['regression']} rows"
    if method == "logistic_regression":
        if target is None or not is_binary(target):
            return False, "needs an outcome with exactly two values (yes/no)"
        return bool(intent.features), "needs at least one predictor column"
    if method in ("pearson_correlation", "spearman_correlation"):
        ok = target is not None and is_numeric(target) and bool(numeric_features)
        return ok, "needs two numeric columns"
    if method == "forecast":
        if intent.date is None:
            return False, "needs a date column"
        if target is None or not is_numeric(target):
            return False, "needs a numeric measure to forecast"
        return rows >= MIN_ROWS["forecast"], f"needs at least {MIN_ROWS['forecast']} dated rows"
    if method == "kmeans_clustering":
        ok = len(numeric_features) >= 2 and rows >= MIN_ROWS["segment"]
        return ok, "needs 2+ numeric columns and 20+ rows"
    if method == "thematic_analysis":
        return intent.text is not None, "needs a free-text column"
    return True, ""


def method_params(method: str, intent: Intent, meta: dict[str, ColumnMeta]) -> dict[str, Any]:
    if method == "descriptive":
        target = intent.target if intent.target and is_numeric(meta[intent.target]) else None
        group = intent.group or (intent.target if intent.target and not target else None)
        return {"target": target, "group": group, "date": intent.date, "agg": intent.agg,
                "top_n": intent.top_n}  # fmt: skip
    if method in ("welch_t_test", "mann_whitney", "anova", "kruskal_wallis", "group_comparison"):
        return {"target": intent.target, "group": intent.group,
                "force_method": None if method == "group_comparison" else method}  # fmt: skip
    if method == "chi_square":
        return {"target": intent.target, "group": intent.group}
    if method in ("linear_regression", "logistic_regression"):
        return {"target": intent.target, "features": intent.features[:MAX_FEATURES]}
    if method in ("pearson_correlation", "spearman_correlation"):
        numeric = [f for f in intent.features if is_numeric(meta[f])]
        return {"target": intent.target, "features": numeric[:1], "force_method": method}
    if method == "forecast":
        return {
            "target": intent.target,
            "date": intent.date,
            "horizon": intent.horizon,
            "freq": intent.freq,
        }
    if method == "kmeans_clustering":
        return {"features": [f for f in intent.features if is_numeric(meta[f])][:MAX_FEATURES]}
    if method == "thematic_analysis":
        return {"text": intent.text, "focus": intent.focus, "ratings": intent.ratings}
    return {}


def build_plan(
    intent: Intent, columns: list[ColumnMeta], rows: int, group_count: int | None
) -> Plan:
    meta = {c.name: c for c in columns}
    _fill_defaults(intent, columns, meta)
    auto = _auto_method(intent, meta)
    auto_ok, auto_reason = check_method(auto, intent, meta, rows, group_count)
    verdict, chosen, reason, alternative = "suitable", auto, "", None

    if intent.user_method and intent.user_method != auto:
        method = intent.user_method
        ok, why = check_method(method, intent, meta, rows, group_count)
        if ok:
            chosen, reason = method, f"You asked for a {NAMES[method]}, and the data fits it."
            if method in ("welch_t_test", "anova") and auto == "group_comparison":
                verdict, reason = "caveats", reason + " Normality is checked; see the checks tab."
        else:
            verdict = "not_suitable"
            chosen = auto if auto_ok else "descriptive"
            alternative = chosen
            reason = f"A {NAMES[method]} {why}, so we used a {NAMES[chosen]} instead."
    elif not auto_ok:
        chosen, verdict = "descriptive", "caveats"
        reason = f"A {NAMES[auto]} {auto_reason}, so here is a descriptive summary instead."
        alternative = auto
    else:
        reason = _why(auto, intent)
    if intent.user_method == auto and auto_ok:
        reason = f"You asked for a {NAMES[auto]}, and the data fits it. " + _why(auto, intent)

    if chosen == "descriptive" and intent.goal != "describe":
        intent.goal = "describe"
    used = [
        c for c in [intent.target, intent.group, intent.date, intent.text, *intent.features] if c
    ]
    if intent.focus and chosen == "thematic_analysis":
        used.append(intent.focus["column"])
    return Plan(
        goal=intent.goal, chosen_method=chosen, verdict=verdict, reason=reason.strip(),
        params=method_params(chosen, intent, meta), user_method=intent.user_method, alternative=alternative,
        target_column=intent.target or intent.text, columns_used=list(dict.fromkeys(used)),
        steps=["Profile the data (EDA)", "Clean the columns used", f"Run {NAMES[chosen]}",
               "Check assumptions", "Explain the result"],
    )  # fmt: skip


def _why(method: str, intent: Intent) -> str:
    return {
        "descriptive": "A descriptive summary answers what is happening in the data.",
        "group_comparison": f"Comparing {intent.target} across {intent.group} groups calls for a significance "
        "test; the exact test is picked from the group count and normality.",
        "chi_square": f"Both {intent.target} and {intent.group} are categories, so a chi-square test fits.",
        "linear_regression": f"{intent.target} is numeric, so linear regression shows what drives it.",
        "logistic_regression": f"{intent.target} is a yes/no outcome, so logistic regression fits.",
        "pearson_correlation": "Two numeric columns: correlation measures how they move together.",
        "spearman_correlation": "Two numeric columns: rank correlation measures how they move together.",
        "forecast": f"There is a date and a numeric measure, so a time-series forecast of {intent.target} fits.",
        "kmeans_clustering": "Several numeric columns: k-means groups similar rows into segments.",
        "thematic_analysis": _why_themes(intent),
    }.get(method, "")


def _why_themes(intent: Intent) -> str:
    reason = f"{intent.text} holds free text, so thematic analysis groups similar responses."
    if not intent.focus:
        return reason
    return (
        f"{reason} The question is about {intent.focus['tone']} responses, so it reads those rows "
        f"(marked by {intent.focus['column']}) and compares their wording and scores with the rest."
    )
