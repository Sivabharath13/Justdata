"""Write a DataFrame to ds_{id} idempotently: load into ds_{id}_tmp, then swap (ADR 001)."""

import pandas as pd
from sqlalchemy import Engine, text
from sqlalchemy.types import Boolean, DateTime, Float, Integer, Text

CHUNK_ROWS = 1000
SQL_TYPES = {
    "int": Integer(),
    "float": Float(),
    "bool": Boolean(),
    "date": DateTime(),
    "text": Text(),
}


def dataset_table(dataset_id: int) -> str:
    # Integer ids only, never user text (security rule).
    return f"ds_{int(dataset_id)}"


def write_dataset_table(
    engine: Engine, dataset_id: int, frame: pd.DataFrame, dtypes: dict[str, str]
) -> str:
    table = dataset_table(dataset_id)
    temp = f"{table}_tmp"
    with engine.begin() as connection:
        connection.execute(text(f"DROP TABLE IF EXISTS `{temp}`"))
    frame.to_sql(
        temp,
        engine,
        index=False,
        if_exists="fail",
        chunksize=CHUNK_ROWS,
        method="multi",
        dtype={column: SQL_TYPES[dtypes[column]] for column in frame.columns},
    )
    with engine.begin() as connection:
        connection.execute(text(f"DROP TABLE IF EXISTS `{table}`"))
        connection.execute(text(f"RENAME TABLE `{temp}` TO `{table}`"))
    return table


def read_dataset_table(engine: Engine, dataset_id: int, max_rows: int) -> pd.DataFrame:
    table = dataset_table(dataset_id)
    query = text(f"SELECT * FROM `{table}` LIMIT :limit")  # noqa: S608 - name from int id
    with engine.connect() as connection:
        return pd.read_sql(query, connection, params={"limit": max_rows})
