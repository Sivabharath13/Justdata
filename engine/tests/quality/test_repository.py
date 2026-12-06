"""DB tests (justdata_test): saving recommendations keeps decisions; replay never writes ds_{id}."""

from collections.abc import Iterator

import pandas as pd
import pytest
from sqlalchemy import Engine, text

from app.ingest.store import read_dataset_table, write_dataset_table
from app.quality.operations import apply_steps
from app.repository import AppliedStep, ColumnMeta, get_applied_steps, save_recommendations

# Mirrors web/database/migrations/2026_12_07_000001_create_data_quality_recommendations_table.php
# without the FKs (the engine test DB has no datasets/users tables).
RECOMMENDATIONS_DDL = """
CREATE TABLE data_quality_recommendations (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, dataset_id BIGINT UNSIGNED NOT NULL,
  check_key VARCHAR(220) NOT NULL, issue_type VARCHAR(30) NOT NULL, column_name VARCHAR(190) NULL,
  severity ENUM('high','medium','low') NOT NULL, title VARCHAR(190) NOT NULL,
  explanation TEXT NOT NULL, evidence JSON NOT NULL, options JSON NOT NULL,
  suggested_option VARCHAR(40) NULL, chosen_option VARCHAR(40) NULL,
  worded_by VARCHAR(20) NOT NULL DEFAULT 'rules',
  status ENUM('pending','applied','dismissed') NOT NULL DEFAULT 'pending',
  decided_at TIMESTAMP NULL, decided_by BIGINT UNSIGNED NULL,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL,
  UNIQUE (dataset_id, check_key), INDEX (dataset_id, status)
)
"""
DATASET_ID = 990001


@pytest.fixture
def recs_db(db: Engine) -> Iterator[Engine]:
    with db.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS data_quality_recommendations"))
        connection.execute(text(RECOMMENDATIONS_DDL))
    yield db
    with db.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS data_quality_recommendations"))
        connection.execute(text(f"DROP TABLE IF EXISTS ds_{DATASET_ID}"))


def _rec(key: str, column: str | None, title: str = "t") -> dict:
    options = [{"key": "fill_median", "label": "Median", "action": "fill_missing",
                "params": {"strategy": "median"}}]  # fmt: skip
    return {"check_key": key, "issue_type": key.split(":")[0], "column": column,
            "severity": "low", "title": title, "explanation": "e",
            "evidence": {"count": 1, "pct": 10.0, "rows": 10, "estimated": False},
            "options": options, "suggested": "fill_median", "worded_by": "rules"}  # fmt: skip


def _rows(engine: Engine) -> dict[str, dict]:
    sql = text("SELECT * FROM data_quality_recommendations WHERE dataset_id = :id")
    with engine.connect() as connection:
        return {
            r["check_key"]: dict(r) for r in connection.execute(sql, {"id": DATASET_ID}).mappings()
        }


@pytest.mark.db
def test_recheck_keeps_decisions_and_replaces_pending(recs_db: Engine) -> None:
    with recs_db.begin() as connection:
        save_recommendations(
            connection, DATASET_ID, [_rec("missing:a", "a"), _rec("missing:b", "b")]
        )
        connection.execute(text(
            "UPDATE data_quality_recommendations SET status = 'applied', chosen_option = 'fill_median'"
            " WHERE check_key = 'missing:a'"
        ))  # fmt: skip
    with recs_db.begin() as connection:
        save_recommendations(
            connection, DATASET_ID, [_rec("missing:a", "a", "new"), _rec("missing:c", "c")]
        )
    rows = _rows(recs_db)
    assert set(rows) == {"missing:a", "missing:c"}  # b went away, c is new
    assert rows["missing:a"]["status"] == "applied" and rows["missing:a"]["title"] == "new"
    assert get_applied_steps(recs_db, DATASET_ID) == [
        AppliedStep("fill_missing", "a", {"strategy": "median"})
    ]


@pytest.mark.db
def test_chosen_option_not_in_the_list_replays_as_unknown(recs_db: Engine) -> None:
    with recs_db.begin() as connection:
        save_recommendations(connection, DATASET_ID, [_rec("missing:a", "a")])
        connection.execute(text(
            "UPDATE data_quality_recommendations SET status = 'applied', chosen_option = 'drop_all'"
        ))  # fmt: skip
    assert get_applied_steps(recs_db, DATASET_ID) == [AppliedStep("unknown", "a")]


@pytest.mark.db
def test_replay_leaves_the_stored_dataset_unchanged(recs_db: Engine) -> None:
    frame = pd.DataFrame({"price": [1.0, None, 3.0, 3.0], "region": ["N", "S", None, None]})
    write_dataset_table(recs_db, DATASET_ID, frame, {"price": "float", "region": "text"})
    before = read_dataset_table(recs_db, DATASET_ID, 100)
    columns = [ColumnMeta("price", "price", "float", None, 2, 25.0),
               ColumnMeta("region", "region", "text", None, 2, 50.0)]  # fmt: skip
    steps = [AppliedStep("fill_missing", "price", {"strategy": "median"}),
             AppliedStep("drop_duplicate_rows", None), AppliedStep("drop_column", "region")]  # fmt: skip
    fixed, _, _ = apply_steps(before, steps, columns)
    assert list(fixed.columns) == ["price"] and fixed["price"].isna().sum() == 0
    pd.testing.assert_frame_equal(read_dataset_table(recs_db, DATASET_ID, 100), before)
