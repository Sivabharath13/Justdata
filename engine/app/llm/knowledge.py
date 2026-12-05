"""Method knowledge the LLM can look up (the RAG slice, M19, will extend this with documents)."""

from typing import Any

METHOD_GUIDE: dict[str, dict[str, Any]] = {
    "descriptive": {
        "use_when": "What is happening? Totals, averages, top-N, breakdowns, trends over time.",
        "needs": "Any columns. Optional target (numeric), group, date.",
        "assumptions": [],
        "alternatives": ["run_sql for custom breakdowns"],
    },
    "group_comparison": {
        "use_when": "Is a numeric measure different between groups? Picks Welch t / Mann-Whitney / ANOVA /"
        " Kruskal-Wallis from group count and normality.",
        "needs": "target (numeric), group (category with 2+ groups), 6+ rows.",
        "assumptions": ["independent rows", "normality checked automatically", "equal variance not assumed"],
        "alternatives": ["welch_t_test", "mann_whitney", "anova", "kruskal_wallis"],
    },
    "welch_t_test": {"use_when": "Two groups, numeric measure, roughly normal.",
                     "needs": "target numeric, group with exactly 2 values.",
                     "assumptions": ["normality per group (n>=30 relaxes it)"],
                     "alternatives": ["mann_whitney (skewed data or outliers)"]},
    "mann_whitney": {"use_when": "Two groups, skewed data, outliers or ordinal scores.",
                     "needs": "target numeric, group with exactly 2 values.",
                     "assumptions": ["similar distribution shapes to read it as a median difference"],
                     "alternatives": ["welch_t_test"]},
    "anova": {"use_when": "Three or more groups, numeric measure, roughly normal.",
              "needs": "target numeric, group with 3+ values.",
              "assumptions": ["normality", "similar variances"], "alternatives": ["kruskal_wallis"]},
    "kruskal_wallis": {"use_when": "Three or more groups with skewed data or outliers.",
                       "needs": "target numeric, group with 3+ values.",
                       "assumptions": [], "alternatives": ["anova"]},
    "chi_square": {"use_when": "Are two category columns related (e.g. class vs recommended)?",
                   "needs": "target and group both categories.",
                   "assumptions": ["expected count >= 5 in most cells"], "alternatives": ["descriptive crosstab"]},
    "linear_regression": {"use_when": "What drives a numeric outcome; size of each driver holding others fixed.",
                          "needs": "target numeric (not yes/no), features, 20+ rows.",
                          "assumptions": ["linearity", "no strong multicollinearity", "residuals roughly normal"],
                          "alternatives": ["pearson_correlation for one driver", "logistic_regression for yes/no"]},
    "logistic_regression": {"use_when": "What drives a yes/no outcome (churn, recommended, converted).",
                            "needs": "target with exactly 2 values, features.",
                            "assumptions": ["enough events per feature (~10)", "no perfect separation"],
                            "alternatives": ["chi_square for one category driver"]},
    "pearson_correlation": {"use_when": "Do two numeric columns move together (linear)?",
                            "needs": "target numeric and one numeric feature.",
                            "assumptions": ["linear relationship", "no extreme outliers"],
                            "alternatives": ["spearman_correlation"]},
    "spearman_correlation": {"use_when": "Monotonic relationship, ranks, ordinal scores or outliers.",
                             "needs": "target numeric and one numeric feature.",
                             "assumptions": [], "alternatives": ["pearson_correlation"]},
    "forecast": {"use_when": "What will a measure be in future periods?",
                 "needs": "date column, numeric target, 8+ dated rows (more for seasonality).",
                 "assumptions": ["past pattern continues", "regular time steps after resampling"],
                 "alternatives": ["descriptive trend by month"]},
    "kmeans_clustering": {"use_when": "Group similar rows into segments.",
                          "needs": "2+ numeric features, 20+ rows.",
                          "assumptions": ["features scaled (done automatically)", "round-ish clusters"],
                          "alternatives": ["descriptive breakdown by an existing category"]},
    "thematic_analysis": {"use_when": "Main themes in free text (reviews, comments, survey answers).",
                          "needs": "text column with free text, 15+ rows.",
                          "assumptions": ["keyword-based themes, not sentiment"],
                          "alternatives": ["run_sql/run_python on rating columns for sentiment proxies"]},
}  # fmt: skip


def method_guide(method: str | None) -> dict[str, Any]:
    if method and method in METHOD_GUIDE:
        return {method: METHOD_GUIDE[method]}
    return {name: entry["use_when"] for name, entry in METHOD_GUIDE.items()}
