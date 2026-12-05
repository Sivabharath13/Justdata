from pathlib import Path

import pandas as pd
import pytest

from app.ingest.columns import clean_names
from app.ingest.loader import load_file
from app.ingest.store import rows_per_insert
from app.ingest.types import infer_column


def test_clean_names_snake_case_unique_and_unicode() -> None:
    assert clean_names(["Order Date", "Revenue ($)", "revenue", "Città", ""]) == [
        "order_date",
        "revenue",
        "revenue_2",
        "citta",
        "column",
    ]


@pytest.mark.parametrize(
    ("values", "dtype"),
    [
        (["1", "2", "3"], "int"),
        (["$1,200.50", "$3.10", "(4.00)"], "float"),
        (["true", "false", "true"], "bool"),
        (["yes", "no", "yes"], "text"),
        (["2025-01-31", "2025-02-28", "2025-03-31"], "date"),
        (["apple", "pear", "fig"], "text"),
        ([None, None, None], "text"),
    ],
)
def test_infer_column_types(values: list[str | None], dtype: str) -> None:
    _series, inferred, _share = infer_column(pd.Series(values, dtype="object"))
    assert inferred == dtype


def test_currency_percent_and_accounting_negatives() -> None:
    converted, _dtype, _share = infer_column(pd.Series(["$1,000", "50%", "(20)"]))
    assert converted.tolist() == [1000.0, 0.5, -20.0]


def test_day_first_dates_detected() -> None:
    converted, dtype, _share = infer_column(pd.Series(["13/01/2025", "02/03/2025", "25/12/2025"]))
    assert dtype == "date"
    assert converted.iloc[1] == pd.Timestamp("2025-03-02")


def test_csv_with_title_rows_and_semicolons(tmp_path: Path) -> None:
    path = tmp_path / "messy.csv"
    path.write_text("Sales export\n\nName;Amount\nAnna;10\nBo;20\n", encoding="utf-8")
    loaded = load_file(path, "csv", 1000)
    assert loaded.original_columns == ["Name", "Amount"]
    assert len(loaded.frame) == 2


def test_csv_with_unicode_header_and_one_row(tmp_path: Path) -> None:
    path = tmp_path / "one.csv"
    path.write_text("Größe,Preis\n1,2\n", encoding="utf-8")
    loaded = load_file(path, "csv", 1000)
    assert loaded.original_columns == ["Größe", "Preis"]
    assert len(loaded.frame) == 1


def test_empty_csv_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(Exception):  # noqa: B017 - any JobFailed/ValueError is fine
        load_file(path, "csv", 1000)


def test_insert_batch_fits_packet_limit() -> None:
    long_reviews = pd.DataFrame({"review": ["x" * 3000] * 2000, "score": [1] * 2000})
    rows = rows_per_insert(long_reviews, packet_bytes=1_048_576)
    assert 1 <= rows < 1000
    assert rows * 3000 < 1_048_576


def test_insert_batch_short_rows_and_huge_row() -> None:
    assert rows_per_insert(pd.DataFrame({"a": [1, 2]}), packet_bytes=1_048_576) == 1000
    assert rows_per_insert(pd.DataFrame({"a": ["x" * 2_000_000]}), packet_bytes=1_048_576) == 1
