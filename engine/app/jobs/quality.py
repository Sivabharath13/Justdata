"""Data quality recommendations (M24): built at ingest, and again by the `quality` (re-check) job.

The re-check re-profiles the stored ds_{id} (read only) so datasets uploaded before M24 get the
same structured facts, then refreshes pending recommendations. Applied and dismissed ones are kept.
"""

from typing import Any

import pandas as pd
from sqlalchemy import Connection

from app.config import get_settings
from app.ingest.store import dataset_table, read_dataset_table
from app.ingest.types import infer_types
from app.jobs import queue
from app.jobs.analyze import restore_types
from app.jobs.context import JobContext
from app.jobs.payloads import QualityPayloadV1
from app.jobs.types import ErrorCode, JobFailed, LeaseLost
from app.llm.user_settings import client_for_user, load_user_llm
from app.profile.profiler import DatasetProfile, profile_dataframe
from app.quality.recommend import build_recommendations
from app.quality.wording import reword
from app.repository import (
    ColumnMeta,
    get_columns,
    get_dataset,
    save_profile,
    save_recommendations,
)


def recommendations_for(context: JobContext, profile: DatasetProfile) -> list[dict[str, Any]]:
    """Rules first; the user's LLM (when enabled) only rewrites the wording."""
    settings = get_settings()
    client = client_for_user(load_user_llm(context.engine, context.job.user_id, settings), settings)
    return [rec.as_dict() for rec in reword(client, build_recommendations(profile))]


def profile_stored(frame: pd.DataFrame, columns: list[ColumnMeta]) -> DatasetProfile:
    """Profile a stored table with the dtypes found at ingest; numeric shares are re-measured
    on the text columns only (the stored table keeps their original text)."""
    text_columns = [c.name for c in columns if c.dtype == "text"]
    _, _, shares = infer_types(frame[text_columns].astype("string"))
    dtypes = {c.name: c.dtype for c in columns}
    return profile_dataframe(frame, [c.original_name for c in columns], dtypes, shares)


def run_quality(context: JobContext, _payload: QualityPayloadV1) -> None:
    settings = get_settings()
    engine = context.engine
    dataset = get_dataset(engine, context.job.dataset_id) if context.job.dataset_id else None
    if dataset is None or dataset.status != "ready":
        raise JobFailed(ErrorCode.DATASET_NOT_FOUND)

    context.report(10, "Loading your data")
    columns = get_columns(engine, dataset.id)
    frame = restore_types(read_dataset_table(engine, dataset.id, settings.max_rows), columns)

    context.report(40, "Checking data quality")
    profile = profile_stored(frame, columns)

    context.report(70, "Writing suggested fixes")
    recommendations = recommendations_for(context, profile)

    def write(connection: Connection) -> None:
        save_profile(connection, dataset.id, dataset_table(dataset.id), len(frame),
                     dataset.sheet_name, profile)  # fmt: skip
        save_recommendations(connection, dataset.id, recommendations)

    if not queue.complete(engine, context.job.id, context.worker_id, write=write):
        raise LeaseLost
    context.completed = True
