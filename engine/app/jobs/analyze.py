"""Analyze job: question -> intent -> plan (+ validator) -> clean -> EDA + method -> charts -> report."""

from collections.abc import Callable
from typing import Any

import pandas as pd

from app.clean.cleaner import clean_for_analysis
from app.config import get_settings
from app.ingest.store import read_dataset_table
from app.intent.parser import parse_question
from app.jobs import queue
from app.jobs.context import JobContext
from app.jobs.payloads import AnalyzePayloadV1
from app.jobs.types import ErrorCode, JobFailed, LeaseLost
from app.methods.clustering import run_clustering
from app.methods.descriptive import run_descriptive
from app.methods.eda import run_eda
from app.methods.forecast import run_forecast
from app.methods.hypothesis import compare_categorical, compare_numeric
from app.methods.regression import correlation, linear_regression, logistic_regression
from app.methods.thematic import run_thematic
from app.report.narrative import build_report
from app.repository import ColumnMeta, get_columns, get_dataset, save_analysis
from app.router.router import build_plan

Method = Callable[[pd.DataFrame, dict[str, Any]], dict[str, Any]]
METHODS: dict[str, Method] = {
    "descriptive": run_descriptive,
    "group_comparison": compare_numeric, "welch_t_test": compare_numeric, "mann_whitney": compare_numeric,
    "anova": compare_numeric, "kruskal_wallis": compare_numeric, "chi_square": compare_categorical,
    "linear_regression": linear_regression, "logistic_regression": logistic_regression,
    "pearson_correlation": correlation, "spearman_correlation": correlation,
    "forecast": run_forecast, "kmeans_clustering": run_clustering, "thematic_analysis": run_thematic,
}  # fmt: skip
MAX_CHARTS = 4


def restore_types(frame: pd.DataFrame, columns: list[ColumnMeta]) -> pd.DataFrame:
    """MySQL returns ints with NULLs as floats and bools as 0/1; put the profiled types back."""
    for column in columns:
        if column.name not in frame.columns:
            continue
        if column.dtype == "date":
            frame[column.name] = pd.to_datetime(frame[column.name], errors="coerce")
        elif column.dtype in ("int", "float"):
            frame[column.name] = pd.to_numeric(frame[column.name], errors="coerce")
        elif column.dtype == "bool":
            frame[column.name] = frame[column.name].map({1: "true", 0: "false"})
        else:
            frame[column.name] = frame[column.name].astype("string")
    return frame


def analyse(frame: pd.DataFrame, columns: list[ColumnMeta], question: str,
            report: Callable[[int, str], None]) -> dict[str, Any]:  # fmt: skip
    """Pure pipeline (no DB writes), so it can be tested on a DataFrame."""
    meta = {c.name: c for c in columns}
    report(15, "Understanding the question")
    intent = parse_question(question, columns)
    group_count = int(frame[intent.group].nunique()) if intent.group else None
    plan = build_plan(intent, columns, len(frame), group_count)
    if plan.params.get("group") and plan.params["group"] != intent.group:
        group_count = int(frame[plan.params["group"]].nunique())

    report(30, "Exploring the data")
    eda = run_eda(frame, meta)

    report(45, "Cleaning the columns used")
    data, cleaning = clean_for_analysis(frame, plan.columns_used)

    report(60, f"Running {plan.chosen_method.replace('_', ' ')}")
    main = METHODS[plan.chosen_method](data, plan.params)

    report(85, "Writing the explanation")
    plan_dict = plan.as_dict()
    report_dict = build_report(
        main, eda, plan_dict, question, extra_evidence=[c["rows_affected"] for c in cleaning]
    )
    charts = (main["charts"] + (eda["charts"] if plan.chosen_method == "descriptive" else []))[
        :MAX_CHARTS
    ]
    tables = main["tables"] + (eda["tables"] if plan.chosen_method == "descriptive" else [])
    metrics = main["metrics"] or eda["metrics"]
    return {
        "plan": plan_dict,
        "cleaning": cleaning,
        "result": {**main, "tables": tables, "metrics": metrics},
        "charts": charts,
        "report": report_dict,
    }


def run_analyze(context: JobContext, _payload: AnalyzePayloadV1) -> None:
    settings = get_settings()
    engine = context.engine
    dataset = get_dataset(engine, context.job.dataset_id) if context.job.dataset_id else None
    if dataset is None or dataset.status != "ready":
        raise JobFailed(ErrorCode.DATASET_NOT_FOUND)
    question = (context.job.question or "").strip()
    if not question:
        raise JobFailed(ErrorCode.INVALID_PAYLOAD, "Please type a question.")

    context.report(5, "Loading your data")
    columns = get_columns(engine, dataset.id)
    frame = restore_types(read_dataset_table(engine, dataset.id, settings.max_rows), columns)
    if frame.empty:
        raise JobFailed(ErrorCode.ANALYSIS_FAILED, "The dataset has no rows to analyse.")

    try:
        output = analyse(frame, columns, question, context.report)
    except (ValueError, KeyError, ZeroDivisionError) as error:
        raise JobFailed(ErrorCode.ANALYSIS_FAILED,
                        "This question could not be answered with this data. Try naming the columns.") from error  # fmt: skip

    if not queue.complete(engine, context.job.id, context.worker_id,
                          write=lambda connection: save_analysis(connection, context.job.id, output)):  # fmt: skip
        raise LeaseLost
    context.completed = True
