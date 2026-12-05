import pytest
from sqlalchemy import Engine, text

from app.jobs import queue
from app.jobs.heartbeat import Heartbeat
from app.jobs.types import ErrorCode
from tests.conftest import fetch_job, insert_job

pytestmark = pytest.mark.db

WORKER = "test-host:1:aaaa0001"
OTHER = "test-host:2:bbbb0002"


def expire_lease(engine: Engine, job_id: int, seconds_ago: int = 300) -> None:
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE analysis_jobs SET locked_at = NOW() - INTERVAL :s SECOND WHERE id = :id"),
            {"s": seconds_ago, "id": job_id},
        )


def test_claim_takes_the_oldest_queued_job_and_marks_it_running(db: Engine) -> None:
    first = insert_job(db)
    insert_job(db)

    job = queue.claim(db, WORKER)

    assert job is not None and job.id == first and job.attempts == 1
    row = fetch_job(db, first)
    assert row["status"] == "running"
    assert row["locked_by"] == WORKER
    assert row["locked_at"] is not None and row["started_at"] is not None


def test_claim_returns_none_when_queue_is_empty(db: Engine) -> None:
    insert_job(db, status="done")

    assert queue.claim(db, WORKER) is None


def test_terminal_and_paused_jobs_are_never_claimed(db: Engine) -> None:
    for status in ("done", "failed", "cancelled", "awaiting_approval", "running"):
        insert_job(db, status=status)

    assert queue.claim(db, WORKER) is None


def test_two_workers_never_get_the_same_job(db: Engine) -> None:
    first = insert_job(db)
    second = insert_job(db)

    # Worker A holds the row lock on the first job mid-claim; worker B must skip it.
    with db.connect().execution_options(isolation_level="READ COMMITTED") as holder:
        transaction = holder.begin()
        holder.execute(
            text("SELECT id FROM analysis_jobs WHERE id = :id FOR UPDATE"), {"id": first}
        )

        job_b = queue.claim(db, OTHER)

        transaction.rollback()

    assert job_b is not None and job_b.id == second


def test_fenced_writes_fail_for_another_worker(db: Engine) -> None:
    job = queue.claim(db, WORKER) if insert_job(db) else None
    assert job is not None

    assert queue.update_progress(db, job.id, OTHER, 50, "x") is False
    assert queue.complete(db, job.id, OTHER) is False
    assert queue.update_progress(db, job.id, WORKER, 50, "Half way") is True
    assert fetch_job(db, job.id)["progress"] == 50


def test_complete_sets_done_100_and_clears_lease(db: Engine) -> None:
    job = queue.claim(db, WORKER) if insert_job(db) else None
    assert job is not None

    assert queue.complete(db, job.id, WORKER) is True

    row = fetch_job(db, job.id)
    assert (row["status"], row["progress"], row["locked_by"], row["locked_at"]) == (
        "done",
        100,
        None,
        None,
    )
    assert row["finished_at"] is not None


def test_writes_after_cancel_are_rejected(db: Engine) -> None:
    job_id = insert_job(db)
    job = queue.claim(db, WORKER)
    assert job is not None
    with db.begin() as connection:  # what PHP JobService::cancel does
        connection.execute(
            text("UPDATE analysis_jobs SET status='cancelled' WHERE id=:id"), {"id": job_id}
        )

    assert queue.update_progress(db, job_id, WORKER, 10, "x") is False
    assert queue.complete(db, job_id, WORKER) is False
    assert fetch_job(db, job_id)["status"] == "cancelled"


def test_reaper_requeues_expired_lease_below_max_attempts(db: Engine) -> None:
    job_id = insert_job(db)
    queue.claim(db, WORKER)
    expire_lease(db, job_id)

    assert queue.reap(db, lease_seconds=120, max_attempts=3) == 1

    row = fetch_job(db, job_id)
    assert (row["status"], row["locked_by"], row["error_code"]) == ("queued", None, None)
    assert queue.update_progress(db, job_id, WORKER, 10, "x") is False  # old worker is fenced out


def test_reaper_fails_job_at_max_attempts(db: Engine) -> None:
    job_id = insert_job(db, attempts=2)
    queue.claim(db, WORKER)  # attempts -> 3
    expire_lease(db, job_id)

    queue.reap(db, lease_seconds=120, max_attempts=3)

    row = fetch_job(db, job_id)
    assert (row["status"], row["error_code"]) == ("failed", ErrorCode.LEASE_EXPIRED)
    assert row["finished_at"] is not None


def test_reaper_leaves_fresh_leases_alone(db: Engine) -> None:
    job_id = insert_job(db)
    queue.claim(db, WORKER)

    assert queue.reap(db, lease_seconds=120, max_attempts=3) == 0
    assert fetch_job(db, job_id)["status"] == "running"


def test_heartbeat_refreshes_the_lease(db: Engine) -> None:
    job_id = insert_job(db)
    queue.claim(db, WORKER)
    expire_lease(db, job_id, seconds_ago=100)
    import threading

    beat = Heartbeat(db, job_id, WORKER, interval=1, lease_lost=threading.Event())

    assert beat.beat() is True
    assert queue.reap(db, lease_seconds=60, max_attempts=3) == 0


def test_heartbeat_flags_lost_lease(db: Engine) -> None:
    import threading

    job_id = insert_job(db)
    queue.claim(db, WORKER)
    lost = threading.Event()

    assert Heartbeat(db, job_id, OTHER, interval=1, lease_lost=lost).beat() is False
    assert lost.is_set()


def test_connections_use_utc(db: Engine) -> None:
    with db.connect() as connection:
        assert connection.execute(text("SELECT @@session.time_zone")).scalar() == "+00:00"
