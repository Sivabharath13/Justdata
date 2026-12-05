"""analysis_jobs access for the worker (ADR 001).

Every write after the claim is fenced: WHERE id AND status='running' AND locked_by=worker.
A False return means the lease was lost (reaped or cancelled): stop without writing results.
All time comparisons use the database clock, NOW().
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Connection, Engine, TextClause, text

from app.jobs.types import USER_MESSAGES, ErrorCode


@dataclass(frozen=True)
class ClaimedJob:
    id: int
    user_id: int
    dataset_id: int | None
    type: str
    question: str | None
    payload: Any
    attempts: int


_SELECT_NEXT = text(
    "SELECT id, user_id, dataset_id, type, question, payload, attempts FROM analysis_jobs"
    " WHERE status = 'queued' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED"
)
_MARK_RUNNING = text(
    "UPDATE analysis_jobs SET status = 'running', locked_by = :worker, locked_at = NOW(),"
    " attempts = attempts + 1, started_at = COALESCE(started_at, NOW()), progress = 0,"
    " current_step = NULL, error_code = NULL, error = NULL, updated_at = NOW()"
    " WHERE id = :id AND status = 'queued'"
)


def claim(engine: Engine, worker_id: str) -> ClaimedJob | None:
    # READ COMMITTED avoids gap locks that would block PHP INSERTs while we hold the row.
    with engine.connect().execution_options(isolation_level="READ COMMITTED") as connection:
        with connection.begin():
            row = connection.execute(_SELECT_NEXT).mappings().first()
            if row is None:
                return None
            connection.execute(_MARK_RUNNING, {"id": row["id"], "worker": worker_id})
    return ClaimedJob(**{**row, "attempts": row["attempts"] + 1})


# Every write after the claim is fenced on (id, status='running', locked_by=worker).
_PROGRESS = text(
    "UPDATE analysis_jobs SET progress = :progress, current_step = :step, updated_at = NOW()"
    " WHERE id = :id AND status = 'running' AND locked_by = :worker"
)
_HEARTBEAT = text(
    "UPDATE analysis_jobs SET locked_at = NOW(), updated_at = NOW()"
    " WHERE id = :id AND status = 'running' AND locked_by = :worker"
)
_COMPLETE = text(
    "UPDATE analysis_jobs SET status = 'done', progress = 100, finished_at = NOW(),"
    " locked_by = NULL, locked_at = NULL, updated_at = NOW()"
    " WHERE id = :id AND status = 'running' AND locked_by = :worker"
)
_FAIL = text(
    "UPDATE analysis_jobs SET status = 'failed', error_code = :code, error = :message,"
    " finished_at = NOW(), locked_by = NULL, locked_at = NULL, updated_at = NOW()"
    " WHERE id = :id AND status = 'running' AND locked_by = :worker"
)


def _write(engine: Engine, sql: TextClause, params: dict[str, Any]) -> int:
    with engine.begin() as connection:
        return connection.execute(sql, params).rowcount


def update_progress(engine: Engine, job_id: int, worker_id: str, progress: int, step: str) -> bool:
    params = {"id": job_id, "worker": worker_id, "progress": progress, "step": step[:60]}
    return _write(engine, _PROGRESS, params) == 1


def heartbeat(engine: Engine, job_id: int, worker_id: str) -> bool:
    return _write(engine, _HEARTBEAT, {"id": job_id, "worker": worker_id}) == 1


class _FenceLost(Exception):
    pass


def complete(
    engine: Engine,
    job_id: int,
    worker_id: str,
    write: Callable[[Connection], None] | None = None,
) -> bool:
    """Mark done; `write` persists the job's results in the same transaction (ADR 001).

    The fenced status change runs first, so a lost lease writes nothing at all.
    """
    try:
        with engine.begin() as connection:
            if connection.execute(_COMPLETE, {"id": job_id, "worker": worker_id}).rowcount != 1:
                raise _FenceLost
            if write is not None:
                write(connection)
    except _FenceLost:
        return False
    return True


def fail(engine: Engine, job_id: int, worker_id: str, code: ErrorCode, message: str) -> bool:
    params = {"id": job_id, "worker": worker_id, "code": str(code), "message": message[:500]}
    return _write(engine, _FAIL, params) == 1


# One atomic statement; IF() conditions read `attempts`, which this UPDATE never changes.
_REAP = text(
    "UPDATE analysis_jobs SET"
    " error_code = IF(attempts < :max_attempts, NULL, :code),"
    " error = IF(attempts < :max_attempts, NULL, :message),"
    " finished_at = IF(attempts < :max_attempts, NULL, NOW()),"
    " status = IF(attempts < :max_attempts, 'queued', 'failed'),"
    " locked_by = NULL, locked_at = NULL, updated_at = NOW()"
    " WHERE status = 'running' AND locked_at < NOW() - INTERVAL :lease SECOND"
)


def reap(engine: Engine, lease_seconds: int, max_attempts: int) -> int:
    """Requeue (or fail after max attempts) running jobs whose lease expired. Returns rows hit."""
    params = {
        "lease": lease_seconds,
        "max_attempts": max_attempts,
        "code": str(ErrorCode.LEASE_EXPIRED),
        "message": USER_MESSAGES[ErrorCode.LEASE_EXPIRED],
    }
    return _write(engine, _REAP, params)
