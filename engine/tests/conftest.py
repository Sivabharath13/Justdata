"""Shared fixtures. DB tests (marker `db`) use `justdata_test` only; they skip if MySQL is down."""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.db import make_engine

TEST_DATABASE = "justdata_test"

# Mirrors web/database/migrations/2026_12_06_000001_create_analysis_jobs_table.php (no FK to users:
# the engine never writes users). test_schema_contract.py checks both stay in step.
ANALYSIS_JOBS_DDL = """
CREATE TABLE analysis_jobs (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNSIGNED NOT NULL, dataset_id BIGINT UNSIGNED NULL,
  type VARCHAR(20) NOT NULL, question TEXT NULL, payload JSON NULL,
  status ENUM('queued','running','awaiting_approval','done','failed','cancelled')
    NOT NULL DEFAULT 'queued',
  progress TINYINT UNSIGNED NOT NULL DEFAULT 0, current_step VARCHAR(60) NULL,
  attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
  locked_by VARCHAR(60) NULL, locked_at TIMESTAMP NULL,
  started_at TIMESTAMP NULL, finished_at TIMESTAMP NULL,
  error_code VARCHAR(40) NULL, error VARCHAR(500) NULL,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL,
  INDEX (status, locked_at), INDEX (user_id, id), INDEX (dataset_id)
)
"""


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "db: needs MySQL/MariaDB database justdata_test")


@pytest.fixture
def settings() -> Settings:
    from app.config import get_settings

    # Credentials come from engine/.env; the database is always forced to the test one.
    return get_settings().model_copy(
        update={"app_env": "testing", "db_database": TEST_DATABASE, "job_heartbeat_seconds": 1}
    )


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    from app.config import get_settings

    engine = make_engine(get_settings().model_copy(update={"db_database": TEST_DATABASE}))
    try:
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS analysis_jobs"))
            connection.execute(text(ANALYSIS_JOBS_DDL))
    except SQLAlchemyError as error:
        pytest.skip(f"{TEST_DATABASE} not reachable: {type(error).__name__}")
    yield engine
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS analysis_jobs"))
    engine.dispose()


@pytest.fixture
def db(db_engine: Engine) -> Engine:
    with db_engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE analysis_jobs"))
    return db_engine


def insert_job(engine: Engine, **columns: Any) -> int:
    values: dict[str, Any] = {
        "user_id": 1,
        "type": "noop",
        "payload": '{"v": 1, "steps": 2, "step_ms": 0, "fail_at_step": null}',
        "status": "queued",
        **columns,
    }
    names = ", ".join(values)
    placeholders = ", ".join(f":{name}" for name in values)
    sql = text(
        f"INSERT INTO analysis_jobs ({names}, created_at, updated_at)"
        f" VALUES ({placeholders}, NOW(), NOW())"
    )
    with engine.begin() as connection:
        return int(connection.execute(sql, values).lastrowid)


def fetch_job(engine: Engine, job_id: int) -> dict[str, Any]:
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT * FROM analysis_jobs WHERE id = :id"), {"id": job_id}
        ).mappings()
        return dict(row.one())
