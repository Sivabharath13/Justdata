"""Drift guard: the engine's idea of analysis_jobs must match Laravel's migration.

The same literal list is asserted in web/tests/Feature/Jobs/AnalysisJobSchemaTest.php.
"""

import pytest
from sqlalchemy import Engine, text

from app.config import get_settings
from app.db import make_engine

CONTRACT_COLUMNS = [
    "id", "user_id", "dataset_id", "type", "question", "payload", "status", "progress",
    "current_step", "attempts", "locked_by", "locked_at", "started_at", "finished_at",
    "error_code", "error", "created_at", "updated_at",
]  # fmt: skip

COLUMNS_SQL = text(
    "SELECT COLUMN_NAME FROM information_schema.COLUMNS"
    " WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'analysis_jobs' ORDER BY ORDINAL_POSITION"
)


def columns(engine: Engine) -> list[str]:
    with engine.connect() as connection:
        return list(connection.execute(COLUMNS_SQL).scalars())


@pytest.mark.db
def test_test_table_ddl_matches_contract(db: Engine) -> None:
    assert columns(db) == CONTRACT_COLUMNS


@pytest.mark.db
def test_migrated_app_table_matches_contract() -> None:
    engine = make_engine(get_settings())
    try:
        found = columns(engine)
    except Exception as error:  # noqa: BLE001 - any connection problem means "skip"
        pytest.skip(f"app database not reachable: {type(error).__name__}")
    finally:
        engine.dispose()
    if not found:
        pytest.skip("analysis_jobs not migrated yet (run php artisan migrate)")
    assert found == CONTRACT_COLUMNS
