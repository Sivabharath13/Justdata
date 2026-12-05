"""Ingest job: uploaded file -> typed ds_{id} table -> column profiles + health score."""

import logging
from pathlib import Path

from app.config import get_settings
from app.ingest.columns import clean_names
from app.ingest.loader import load_file
from app.ingest.store import write_dataset_table
from app.ingest.types import infer_types
from app.jobs import queue
from app.jobs.context import JobContext
from app.jobs.payloads import IngestPayloadV1
from app.jobs.types import ErrorCode, JobFailed, LeaseLost
from app.profile.profiler import profile_dataframe
from app.repository import get_dataset, save_profile, set_dataset_status

log = logging.getLogger(__name__)


def resolve_upload(file_path: str | None, upload_root: Path) -> Path:
    """Path inside the upload root only; anything else is treated as missing."""
    if not file_path:
        raise JobFailed(ErrorCode.DATASET_NOT_FOUND)
    root = upload_root.resolve()
    path = (root / file_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise JobFailed(ErrorCode.DATASET_NOT_FOUND, "The uploaded file could not be found.")
    return path


def run_ingest(context: JobContext, _payload: IngestPayloadV1) -> None:
    settings = get_settings()
    engine = context.engine
    dataset_id = context.job.dataset_id
    dataset = get_dataset(engine, dataset_id) if dataset_id else None
    if dataset is None:
        raise JobFailed(ErrorCode.DATASET_NOT_FOUND)

    set_dataset_status(engine, dataset.id, "ingesting")
    try:
        context.report(5, "Reading the file")
        loaded = load_file(resolve_upload(dataset.file_path, settings.upload_root), dataset.source_type,
                           settings.max_rows)  # fmt: skip
        frame = loaded.frame
        frame.columns = clean_names(loaded.original_columns)

        context.report(30, "Detecting column types")
        typed, dtypes, numeric_shares = infer_types(frame)

        context.report(50, f"Saving {len(typed):,} rows")
        table = write_dataset_table(engine, dataset.id, typed, dtypes)

        context.report(80, "Checking data quality")
        profile = profile_dataframe(typed, loaded.original_columns, dtypes, numeric_shares)
    except JobFailed as failure:
        set_dataset_status(engine, dataset.id, "failed", failure.message)
        raise
    except Exception:
        set_dataset_status(engine, dataset.id, "failed", "We could not read this file.")
        raise

    # Profile + dataset 'ready' + job 'done' commit together.
    if not queue.complete(
        engine, context.job.id, context.worker_id,
        write=lambda connection: save_profile(connection, dataset.id, table, len(typed),
                                              loaded.sheet_name, profile),
    ):  # fmt: skip
        raise LeaseLost
    context.completed = True
