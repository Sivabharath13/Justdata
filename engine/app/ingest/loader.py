"""Read an uploaded CSV/Excel file into a DataFrame with a sensible header row."""

import csv
import io
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from charset_normalizer import from_bytes

from app.jobs.types import ErrorCode, JobFailed

HEADER_SCAN_ROWS = 15


@dataclass(frozen=True)
class LoadedFile:
    frame: pd.DataFrame
    sheet_name: str | None
    original_columns: list[str]


def load_file(path: Path, source_type: str, max_rows: int) -> LoadedFile:
    if source_type == "excel":
        raw, sheet = _read_excel(path, max_rows)
    else:
        raw, sheet = _read_csv(path, max_rows), None
    frame, headers = _apply_header(raw)
    if frame.empty or frame.shape[1] == 0:
        raise JobFailed(ErrorCode.INGEST_FAILED, "The file has no data rows.")
    return LoadedFile(frame=frame, sheet_name=sheet, original_columns=headers)


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig",):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            pass
    best = from_bytes(data).best()
    if best is None:
        raise JobFailed(
            ErrorCode.INGEST_FAILED, "We could not detect the text encoding of this file."
        )
    return str(best)


def _sniff_delimiter(lines: list[str]) -> str:
    """The delimiter that splits the most lines into the same number (2+) of fields.

    Scoring every candidate beats csv.Sniffer on short files with title lines above the header.
    """
    sample = [line for line in lines if line.strip()][:200]
    best, best_score = ",", 0
    for delimiter in DELIMITERS:
        widths = Counter(len(row) for row in csv.reader(sample, delimiter=delimiter))
        width, count = widths.most_common(1)[0] if widths else (1, 0)
        if width > 1 and count > best_score:
            best, best_score = delimiter, count
    return best


DELIMITERS = (",", ";", "\t", "|")
NA_VALUES = {"", "na", "n/a", "null", "none", "-", "nan", "#n/a", "missing"}


def _read_csv(path: Path, max_rows: int) -> pd.DataFrame:
    text = _decode(path.read_bytes())
    if not text.strip():
        raise JobFailed(ErrorCode.INGEST_FAILED, "The file is empty.")
    delimiter = _sniff_delimiter(text.splitlines())
    try:
        rows = [
            row
            for row in csv.reader(io.StringIO(text), delimiter=delimiter)
            if any(c.strip() for c in row)
        ]
    except csv.Error as error:
        raise JobFailed(ErrorCode.INGEST_FAILED, "This CSV file could not be parsed.") from error
    rows = rows[: max_rows + HEADER_SCAN_ROWS]
    # The most common row length is the table width; title/note lines are shorter.
    width = Counter(len(row) for row in rows).most_common(1)[0][0]
    padded = [(row + [""] * width)[:width] for row in rows]
    frame = pd.DataFrame(padded, dtype="object")
    return frame.map(lambda v: None if str(v).strip().lower() in NA_VALUES else str(v).strip())


def _read_excel(path: Path, max_rows: int) -> tuple[pd.DataFrame, str]:
    try:
        sheets = pd.read_excel(path, sheet_name=None, header=None, dtype=object, nrows=max_rows)
    except Exception as error:  # noqa: BLE001 - openpyxl/xlrd raise many types for bad files
        raise JobFailed(ErrorCode.INGEST_FAILED, "This Excel file could not be opened.") from error
    # The biggest non-empty sheet is usually the data; others are notes or lookups.
    candidates = {name: df.dropna(how="all") for name, df in sheets.items()}
    candidates = {name: df for name, df in candidates.items() if not df.empty}
    if not candidates:
        raise JobFailed(ErrorCode.INGEST_FAILED, "The Excel file has no data.")
    name = max(candidates, key=lambda key: candidates[key].size)
    return candidates[name], str(name)


def _header_row_index(raw: pd.DataFrame) -> int | None:
    """Index of the header row (the first well-filled, mostly-text row), or None if there is none."""
    width = raw.shape[1]
    for index in range(min(HEADER_SCAN_ROWS, len(raw))):
        row = raw.iloc[index]
        filled = row.notna().sum()
        if width > 1 and filled <= 0.5 * width:
            continue  # title or note line above the real header
        texts = sum(1 for value in row.dropna() if not _looks_numeric(value))
        return index if texts >= 0.6 * filled else None
    return None


def _looks_numeric(value: object) -> bool:
    try:
        float(str(value).replace(",", ""))
        return True
    except ValueError:
        return False


def _apply_header(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    raw = raw.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    if raw.empty:
        return raw, []
    header_index = _header_row_index(raw)
    if header_index is None:
        headers = [f"column_{position + 1}" for position in range(raw.shape[1])]
        frame = raw
    else:
        headers = [
            str(value).strip() if pd.notna(value) and str(value).strip() else f"column_{n + 1}"
            for n, value in enumerate(raw.iloc[header_index])
        ]
        frame = raw.iloc[header_index + 1 :].reset_index(drop=True)
    frame.columns = range(len(headers))
    return frame, headers
