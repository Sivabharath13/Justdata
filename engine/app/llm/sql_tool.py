"""run_sql for the LLM: one read-only SELECT over an in-memory SQLite copy of this dataset.

The query never touches MySQL, so it cannot see other users' tables or app tables.
The table is called `data`; the dialect is SQLite.
"""

import re
import sqlite3
from typing import Any

import pandas as pd

MAX_ROWS = 200
MAX_SQL_CHARS = 4000
START = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)
FORBIDDEN = re.compile(
    r"\b(attach|detach|pragma|insert|update|delete|drop|alter|create|replace|vacuum|load_extension)\b",
    re.IGNORECASE,
)


def check_sql(sql: str) -> str | None:
    """Return why the query is refused, or None if it may run."""
    body = sql.strip().rstrip(";")
    if len(body) > MAX_SQL_CHARS:
        return f"Query is longer than {MAX_SQL_CHARS} characters."
    if ";" in body:
        return "Only one statement is allowed."
    if not START.match(body):
        return "Only SELECT (or WITH ... SELECT) queries are allowed."
    if FORBIDDEN.search(body):
        return "The query uses a keyword that is not allowed (read-only access)."
    return None


def _to_sqlite(frame: pd.DataFrame) -> pd.DataFrame:
    copy = frame.copy()
    for column in copy.columns:
        if pd.api.types.is_datetime64_any_dtype(copy[column]):
            copy[column] = copy[column].dt.strftime("%Y-%m-%d %H:%M:%S")
    return copy


class SqlTool:
    def __init__(self, frame: pd.DataFrame) -> None:
        self._connection = sqlite3.connect(":memory:")
        _to_sqlite(frame).to_sql("data", self._connection, index=False)
        self._connection.execute("PRAGMA query_only = ON")

    def run(self, sql: str) -> dict[str, Any]:
        refused = check_sql(sql)
        if refused:
            return {"ok": False, "error": refused}
        try:
            cursor = self._connection.execute(sql.strip().rstrip(";"))
            rows = cursor.fetchmany(MAX_ROWS + 1)
        except sqlite3.Error as error:
            return {"ok": False, "error": f"SQL error: {error}"}
        columns = [d[0] for d in cursor.description or []]
        note = f"Showing the first {MAX_ROWS} rows." if len(rows) > MAX_ROWS else None
        return {
            "ok": True,
            "columns": columns,
            "rows": [list(r) for r in rows[:MAX_ROWS]],
            "note": note,
        }

    def close(self) -> None:
        self._connection.close()
