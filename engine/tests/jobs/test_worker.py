import json
import logging

import pytest
from sqlalchemy import Engine

from app.config import Settings
from app.jobs.handlers import build_handlers
from app.jobs.types import ErrorCode
from app.worker import run_once
from tests.conftest import fetch_job, insert_job

pytestmark = pytest.mark.db

WORKER = "test-host:9:cccc0009"


def noop_payload(steps: int = 3, fail_at_step: int | None = None) -> str:
    return json.dumps({"v": 1, "steps": steps, "step_ms": 0, "fail_at_step": fail_at_step})


def test_empty_queue_processes_nothing(db: Engine, settings: Settings) -> None:
    assert run_once(db, settings, WORKER, build_handlers(settings)) is False


def test_noop_job_runs_to_done(db: Engine, settings: Settings) -> None:
    job_id = insert_job(db, payload=noop_payload(steps=3))

    assert run_once(db, settings, WORKER, build_handlers(settings)) is True

    row = fetch_job(db, job_id)
    assert (row["status"], row["progress"], row["current_step"]) == ("done", 100, "Step 3 of 3")
    assert (row["error_code"], row["locked_by"]) == (None, None)


def test_handled_failure_stores_safe_message(db: Engine, settings: Settings) -> None:
    job_id = insert_job(db, payload=noop_payload(steps=3, fail_at_step=2))

    run_once(db, settings, WORKER, build_handlers(settings))

    row = fetch_job(db, job_id)
    assert (row["status"], row["error_code"]) == ("failed", ErrorCode.ANALYSIS_FAILED)
    assert row["error"] == "The demo job failed on purpose at step 2."
    assert row["current_step"] == "Step 1 of 3"


def test_unknown_type_fails_job(db: Engine, settings: Settings) -> None:
    job_id = insert_job(db, type="teleport", payload='{"v": 1}')

    run_once(db, settings, WORKER, build_handlers(settings))

    assert fetch_job(db, job_id)["error_code"] == ErrorCode.UNKNOWN_TYPE


def test_noop_is_unknown_in_production(db: Engine, settings: Settings) -> None:
    production = settings.model_copy(update={"app_env": "production"})
    job_id = insert_job(db, payload=noop_payload())

    run_once(db, production, WORKER, build_handlers(production))

    assert fetch_job(db, job_id)["error_code"] == ErrorCode.UNKNOWN_TYPE


def test_invalid_payload_fails_job(db: Engine, settings: Settings) -> None:
    job_id = insert_job(db, payload='{"v": 1, "steps": 99, "step_ms": 0}')

    run_once(db, settings, WORKER, build_handlers(settings))

    assert fetch_job(db, job_id)["error_code"] == ErrorCode.INVALID_PAYLOAD


def test_crash_hides_traceback_from_user_but_logs_it(
    db: Engine, settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    def explode(_context: object, _payload: object) -> None:
        raise RuntimeError("secret path /etc/passwd and password=hunter2")

    job_id = insert_job(db, payload=noop_payload())

    with caplog.at_level(logging.ERROR):
        run_once(db, settings, WORKER, {"noop": explode})

    row = fetch_job(db, job_id)
    assert row["error_code"] == ErrorCode.INTERNAL
    assert row["error"] == f"Something went wrong on our side. (job #{job_id})"
    assert "hunter2" not in row["error"]
    assert "hunter2" in caplog.text  # full detail stays in the engine log


def test_lost_lease_discards_result(db: Engine, settings: Settings) -> None:
    from sqlalchemy import text

    def cancel_midway(context, _payload) -> None:  # type: ignore[no-untyped-def]
        with db.begin() as connection:
            connection.execute(
                text("UPDATE analysis_jobs SET status='cancelled' WHERE id=:id"),
                {"id": context.job.id},
            )
        context.report(50, "after cancel")

    job_id = insert_job(db, payload=noop_payload())

    run_once(db, settings, WORKER, {"noop": cancel_midway})

    row = fetch_job(db, job_id)
    assert (row["status"], row["progress"]) == ("cancelled", 0)
