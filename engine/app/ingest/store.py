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


def rows_per_insert(frame: pd.DataFrame, packet_bytes: int) -> int:
    """Rows per multi-row INSERT so one statement stays under max_allowed_packet.

    Sized from the widest row (UTF-8 bytes, x2 for escaping and SQL overhead) and
    half the packet, so long text columns such as reviews cannot drop the connection.
    """
    if frame.empty:
        return CHUNK_ROWS
    as_text = frame.astype("string").fillna("")
    widest = 0
    for column in as_text.columns:
        widest += int(as_text[column].map(lambda value: len(value.encode())).max())
    row_bytes = 2 * widest + 8 * len(frame.columns) + 8
    return max(1, min(CHUNK_ROWS, (packet_bytes // 2) // row_bytes))


def _max_packet(engine: Engine) -> int:
    with engine.connect() as connection:
        return int(connection.execute(text("SELECT @@max_allowed_packet")).scalar_one())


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
        chunksize=rows_per_insert(frame, _max_packet(engine)),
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
