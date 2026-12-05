"""Name -> analysis method. Shared by the rule pipeline and the LLM brain's run_method tool."""

from collections.abc import Callable
from typing import Any

import pandas as pd

from app.methods.clustering import run_clustering
from app.methods.descriptive import run_descriptive
from app.methods.forecast import run_forecast
from app.methods.hypothesis import compare_categorical, compare_numeric
from app.methods.regression import correlation, linear_regression, logistic_regression
from app.methods.thematic import run_thematic

Method = Callable[[pd.DataFrame, dict[str, Any]], dict[str, Any]]
METHODS: dict[str, Method] = {
    "descriptive": run_descriptive,
    "group_comparison": compare_numeric, "welch_t_test": compare_numeric, "mann_whitney": compare_numeric,
    "anova": compare_numeric, "kruskal_wallis": compare_numeric, "chi_square": compare_categorical,
    "linear_regression": linear_regression, "logistic_regression": logistic_regression,
    "pearson_correlation": correlation, "spearman_correlation": correlation,
    "forecast": run_forecast, "kmeans_clustering": run_clustering, "thematic_analysis": run_thematic,
}  # fmt: skip
