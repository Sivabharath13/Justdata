"""Infer column types from text: int, float, bool, date, text."""

import warnings

import pandas as pd

TYPE_THRESHOLD = 0.9  # share of non-null values that must convert
# Only literal true/false become booleans; yes/no stay readable text labels (still a 2-value category).
BOOL_VALUES = {"true": True, "false": False}
CURRENCY_CHARS = r"[$€£₹¥,\s]"


def _to_numeric(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    text = series.astype("string").str.strip()
    negative = text.str.match(r"^\(.*\)$", na=False)  # accounting negatives: (123)
    cleaned = text.str.replace(CURRENCY_CHARS, "", regex=True).str.strip("()")
    percent = cleaned.str.endswith("%", na=False)
    numbers = pd.to_numeric(cleaned.str.rstrip("%"), errors="coerce").astype("Float64")
    numbers = numbers.where(~percent, numbers / 100)
    return numbers.where(~negative, -numbers)


def _day_first(text: pd.Series) -> bool:
    """For dd/mm vs mm/dd: day-first if any first part is > 12 (and no second part is)."""
    parts = text.str.extract(r"^(\d{1,2})[/.-](\d{1,2})[/.-]\d{2,4}")
    first, second = pd.to_numeric(parts[0], errors="coerce"), pd.to_numeric(
        parts[1], errors="coerce"
    )
    return bool((first > 12).any() and not (second > 12).any())


def _to_datetime(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    text = series.astype("string").str.strip()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.to_datetime(text, errors="coerce", format="mixed", dayfirst=_day_first(text))


def _share(converted: pd.Series, original: pd.Series) -> float:
    present = original.notna().sum()
    return float(converted.notna().sum() / present) if present else 0.0


def infer_column(series: pd.Series) -> tuple[pd.Series, str, float]:
    """Returns (converted series, dtype, share of values that converted)."""
    non_null = series.dropna()
    if non_null.empty:
        return series.astype("string"), "text", 0.0

    lowered = non_null.astype(str).str.strip().str.lower()
    if lowered.isin(BOOL_VALUES).all() and lowered.nunique() <= 2:
        return (
            series.astype(str).str.strip().str.lower().map(BOOL_VALUES).astype("boolean"),
            "bool",
            1.0,
        )

    numbers = _to_numeric(series)
    numeric_share = _share(numbers, series)
    if numeric_share >= TYPE_THRESHOLD:
        whole = numbers.dropna()
        if (whole == whole.round()).all() and whole.abs().max() < 2**53:
            return numbers.round().astype("Int64"), "int", numeric_share
        return numbers.astype("float64"), "float", numeric_share

    looks_like_date = lowered.str.contains(
        r"\d{1,4}[-/.]\d{1,2}|\d{1,2}\s+[a-z]{3}|[a-z]{3}\s+\d", regex=True
    )
    if looks_like_date.mean() >= TYPE_THRESHOLD:
        dates = _to_datetime(series)
        date_share = _share(dates, series)
        if date_share >= TYPE_THRESHOLD:
            return dates, "date", date_share

    return series.astype("string").str.strip(), "text", numeric_share


def infer_types(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str], dict[str, float]]:
    converted: dict[str, pd.Series] = {}
    dtypes: dict[str, str] = {}
    numeric_shares: dict[str, float] = {}
    for column in frame.columns:
        converted[column], dtypes[column], numeric_shares[column] = infer_column(frame[column])
    return pd.DataFrame(converted), dtypes, numeric_shares
