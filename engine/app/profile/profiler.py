"""Column profiles, semantic types, issues and a 0-100 data health score."""

import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.jsonable import round_sig, to_jsonable

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.IGNORECASE)
PHONE = re.compile(r"^\+?[\d\s().-]{7,}$")
MONEY_WORDS = ("price", "amount", "revenue", "sales", "cost", "salary", "income", "profit", "spend",
               "fee", "total", "value", "budget", "payment", "usd", "eur", "inr")  # fmt: skip
ID_WORDS = ("id", "uuid", "code", "number", "no", "key")
PII_WORDS = ("email", "e_mail", "phone", "mobile", "ssn", "passport", "address")
GEO_WORDS = ("country", "city", "state", "region", "zip", "postcode", "postal", "lat", "lon")
SAMPLE = 50_000


@dataclass
class ColumnProfile:
    position: int
    name: str
    original_name: str
    dtype: str
    semantic_type: str | None
    missing_pct: float
    n_unique: int
    stats: dict[str, Any] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)


@dataclass
class DatasetProfile:
    columns: list[ColumnProfile]
    health_score: int
    top_issues: list[str]
    duplicate_rows: int
    rows: int = 0
    # Above SAMPLE rows, column stats come from a random sample, so their counts are estimates.
    sampled_rows: int = 0


def _name_has(name: str, words: tuple[str, ...]) -> bool:
    parts = set(name.lower().split("_"))
    return any(word in parts or name.lower().endswith(word) for word in words)


def semantic_type(name: str, dtype: str, series: pd.Series, n_unique: int, rows: int) -> str | None:
    values = series.dropna()
    if dtype == "date":
        return "date"
    if dtype == "text" and not values.empty:
        sample = values.astype(str).head(200)
        if _name_has(name, PII_WORDS) or sample.str.match(EMAIL).mean() > 0.8:
            return "pii"
        if (
            sample.str.match(PHONE).mean() > 0.8
            and sample.str.contains(r"\d{7,}|\d{3}[\s.-]\d{3}").mean() > 0.8
        ):
            return "pii"
    all_unique = rows > 1 and n_unique >= 0.95 * len(values)
    if all_unique and dtype in ("int", "text") and _name_has(name, ID_WORDS):
        return "id"
    if all_unique and dtype == "int" and len(values) > 10:
        steps = values.astype("int64").sort_values().diff().dropna()
        if (steps == 1).mean() > 0.95:
            return "id"  # a running row number
    if _name_has(name, GEO_WORDS):
        return "geo"
    if dtype in ("int", "float"):
        return "money" if _name_has(name, MONEY_WORDS) else None
    if dtype == "bool":
        return "category"
    if dtype == "text":
        text = values.astype(str)
        average_length = text.str.len().mean() if not values.empty else 0
        average_words = text.str.split().str.len().mean() if not values.empty else 0
        if average_length >= 15 and average_words >= 3 and n_unique >= min(30, 0.2 * len(values)):
            return "free_text"
        if n_unique <= max(20, 0.05 * rows) or n_unique <= 50:
            return "category"
    return None


def _numeric_stats(series: pd.Series) -> tuple[dict[str, Any], list[str]]:
    values = series.dropna().astype("float64")
    if values.empty:
        return {}, []
    q1, q3 = values.quantile([0.25, 0.75])
    iqr = q3 - q1
    outliers = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum()) if iqr > 0 else 0
    stats = {
        "mean": round_sig(float(values.mean())),
        "median": round_sig(float(values.median())),
        "std": round_sig(float(values.std())) if len(values) > 1 else None,
        "min": round_sig(float(values.min())),
        "max": round_sig(float(values.max())),
        "outliers": outliers,
    }
    issues = []
    if outliers and outliers / len(values) > 0.01:
        issues.append(f"{outliers} outliers")
    return stats, issues


def profile_column(position: int, name: str, original: str, dtype: str, series: pd.Series,
                   numeric_share: float, rows: int) -> ColumnProfile:  # fmt: skip
    missing_pct = round(float(series.isna().mean() * 100), 2) if rows else 0.0
    n_unique = int(series.nunique(dropna=True))
    issues: list[str] = []
    stats: dict[str, Any] = {}
    if dtype in ("int", "float"):
        stats, issues = _numeric_stats(series)
    elif dtype == "date":
        values = series.dropna()
        if not values.empty:
            stats = {
                "first": values.min().date().isoformat(),
                "last": values.max().date().isoformat(),
            }
    elif not series.dropna().empty:
        top = series.value_counts().head(5)
        stats = {"top": str(top.index[0]), "top_values": to_jsonable(top.to_dict())}
    # Structured facts for the M24 recommendations, so they never re-scan the data.
    stats["missing"] = int(series.isna().sum())
    if dtype == "text":
        stats["numeric_share"] = round(numeric_share, 4)
    if missing_pct >= 50:
        issues.append(f"{missing_pct:.0f}% missing")
    elif missing_pct >= 5:
        issues.append(f"{missing_pct:.1f}% missing")
    if rows > 1 and n_unique == 1:
        issues.append("same value in every row")
    if dtype == "text" and 0.5 <= numeric_share < 0.9:
        issues.append(f"mixed types: {numeric_share:.0%} numbers, rest text")
    semantic = semantic_type(name, dtype, series, n_unique, rows)
    if semantic == "pii":
        issues.append("personal data: excluded from AI prompts")
    return ColumnProfile(
        position, name, original, dtype, semantic, missing_pct, n_unique, stats, issues
    )


def health_score(columns: list[ColumnProfile], duplicate_rows: int, rows: int) -> int:
    score = 100.0
    for column in columns:
        score -= min(column.missing_pct / 4, 12)
        score -= 6 if any("mixed types" in issue for issue in column.issues) else 0
        score -= 4 if any("same value" in issue for issue in column.issues) else 0
        score -= 2 if any("outliers" in issue for issue in column.issues) else 0
    if rows:
        score -= min(duplicate_rows / rows * 100, 15)
    if rows < 20:
        score -= 10
    return int(max(0, min(100, round(score))))


def profile_dataframe(frame: pd.DataFrame, originals: list[str], dtypes: dict[str, str],
                      numeric_shares: dict[str, float]) -> DatasetProfile:  # fmt: skip
    sample = frame.sample(SAMPLE, random_state=0) if len(frame) > SAMPLE else frame
    rows = len(sample)
    columns = [
        profile_column(position, name, originals[position], dtypes[name], sample[name],
                       numeric_shares.get(name, 0.0), rows)  # fmt: skip
        for position, name in enumerate(frame.columns)
    ]
    duplicates = int(frame.duplicated().sum())
    issues = [
        f"{column.name}: {issue}"
        for column in sorted(columns, key=lambda c: -c.missing_pct)
        for issue in column.issues
        if not issue.startswith("personal data")
    ]
    if duplicates:
        issues.insert(0, f"{duplicates} duplicate rows")
    return DatasetProfile(
        columns, health_score(columns, duplicates, len(frame)), issues[:5], duplicates,
        rows=len(frame), sampled_rows=rows if rows < len(frame) else 0,
    )  # fmt: skip
