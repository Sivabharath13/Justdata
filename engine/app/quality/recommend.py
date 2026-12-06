"""Data quality recommendations built from the stored profile (M05). No new scans of the data.

Each recommendation carries code-computed evidence and a fixed list of options; the user picks one
and approves it in the web app. Nothing here changes data (see operations.py for the fixes).
"""

from dataclasses import asdict, dataclass, field
from typing import Any

from app.profile.profiler import ColumnProfile, DatasetProfile

MISSING_MIN_PCT = 5.0  # same threshold the profiler uses for its "% missing" issue
MISSING_DROP_COLUMN_PCT = 50.0
OUTLIER_MIN_SHARE = 0.01  # same threshold as the profiler's "outliers" issue
MIXED_MIN_SHARE, MIXED_MAX_SHARE = 0.5, 0.9
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
NO_VALUE_FIX = ("id", "pii")  # never invent or convert identifiers or personal data


@dataclass(frozen=True)
class Option:
    key: str
    label: str
    action: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class Recommendation:
    check_key: str
    issue_type: str
    column: str | None
    severity: str
    evidence: dict[str, Any]
    options: list[Option]
    suggested: str | None
    title: str
    explanation: str
    worded_by: str = "rules"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _pct(count: int, rows: int) -> float:
    return round(100 * count / rows, 1) if rows else 0.0


def _show(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def _evidence(count: int, profile: DatasetProfile) -> dict[str, Any]:
    """Counts measured on a sample are scaled to the full table and marked as estimates."""
    estimated = profile.sampled_rows > 0
    if estimated:
        count = round(count * profile.rows / profile.sampled_rows)
    return {
        "count": count,
        "pct": _pct(count, profile.rows),
        "rows": profile.rows,
        "estimated": estimated,
    }


def _rows_text(evidence: dict[str, Any]) -> str:
    about = "about " if evidence["estimated"] else ""
    return f"{about}{evidence['count']:,} of {evidence['rows']:,} rows ({_show(evidence['pct'])}%)"


def _duplicates(profile: DatasetProfile) -> list[Recommendation]:
    if not profile.duplicate_rows or not profile.rows:
        return []
    evidence = {
        "count": profile.duplicate_rows,
        "pct": _pct(profile.duplicate_rows, profile.rows),
        "rows": profile.rows,
        "estimated": False,
    }
    return [
        Recommendation(
            "duplicates", "duplicates", None, "high" if evidence["pct"] >= 5 else "medium",
            evidence, [Option("drop_duplicates", "Remove duplicate rows", "drop_duplicate_rows")],
            "drop_duplicates", f"{profile.duplicate_rows:,} duplicate rows",
            f"{_rows_text(evidence)} are exact copies of another row. Duplicates count the same "
            "record twice and can inflate totals and averages.",
        )
    ]  # fmt: skip


def _missing_options(column: ColumnProfile) -> list[Option]:
    options: list[Option] = []
    if column.missing_pct < 100 and column.semantic_type not in NO_VALUE_FIX:
        if column.dtype in ("int", "float"):
            options += [
                Option("fill_median", "Fill with the median", "fill_missing", {"strategy": "median"}),
                Option("fill_mean", "Fill with the average", "fill_missing", {"strategy": "mean"}),
            ]  # fmt: skip
        elif column.dtype in ("text", "bool"):
            options += [
                Option("fill_unknown", 'Fill with "Unknown"', "fill_missing", {"strategy": "constant"}),
                Option("fill_mode", "Fill with the most common value", "fill_missing", {"strategy": "mode"}),
            ]  # fmt: skip
    if column.missing_pct < 100:
        options.append(Option("drop_rows", "Remove rows with a missing value", "drop_missing_rows"))
    if column.missing_pct >= MISSING_DROP_COLUMN_PCT:
        options.append(Option("drop_column", "Remove this column", "drop_column"))
    return options


def _missing(column: ColumnProfile, profile: DatasetProfile) -> list[Recommendation]:
    if column.missing_pct < MISSING_MIN_PCT:
        return []
    evidence = _evidence(int(column.stats.get("missing", 0)), profile)
    options = _missing_options(column)
    if column.missing_pct >= MISSING_DROP_COLUMN_PCT:
        suggested, severity = "drop_column", "high"
    else:
        suggested, severity = options[0].key, "medium" if column.missing_pct >= 20 else "low"
    return [
        Recommendation(
            f"missing:{column.name}", "missing", column.name, severity, evidence, options, suggested,
            f"Missing values in {column.name}",
            f"{column.name} is empty in {_rows_text(evidence)}. Analyses that use this column drop "
            "those rows unless you choose how to handle them.",
        )
    ]  # fmt: skip


def _mixed_types(column: ColumnProfile, profile: DatasetProfile) -> list[Recommendation]:
    share = column.stats.get("numeric_share")
    if column.dtype != "text" or share is None or column.semantic_type in NO_VALUE_FIX:
        return []
    if not MIXED_MIN_SHARE <= share < MIXED_MAX_SHARE:
        return []
    present = (profile.sampled_rows or profile.rows) - int(column.stats.get("missing", 0))
    evidence = _evidence(round(present * (1 - share)), profile)
    return [
        Recommendation(
            f"mixed_types:{column.name}", "mixed_types", column.name, "medium", evidence,
            [Option("to_number", "Convert to numbers (other values become missing)", "convert_to_number")],
            "to_number", f"{column.name} looks numeric but has text values",
            f"{_show(share * 100)}% of the values in {column.name} are numbers, but "
            f"{_rows_text(evidence)} are not. Converting lets it be used in calculations; the "
            "values that are not numbers become missing.",
        )
    ]  # fmt: skip


def _outliers(column: ColumnProfile, profile: DatasetProfile) -> list[Recommendation]:
    outliers = int(column.stats.get("outliers", 0) or 0)
    present = (profile.sampled_rows or profile.rows) - int(column.stats.get("missing", 0))
    if column.dtype not in ("int", "float") or column.semantic_type in NO_VALUE_FIX:
        return []
    if not present or outliers / present <= OUTLIER_MIN_SHARE:
        return []
    evidence = _evidence(outliers, profile)
    return [
        Recommendation(
            f"outliers:{column.name}", "outliers", column.name, "low", evidence,
            [Option("cap_iqr", "Cap extreme values at the usual range (1.5 x IQR)", "cap_outliers", {"k": 1.5})],
            "cap_iqr", f"Unusual values in {column.name}",
            f"{_rows_text(evidence)} have {column.name} values far from the rest. They may be real "
            "(a big order) or errors (a typo). Capping limits their effect on averages.",
        )
    ]  # fmt: skip


def _constant(column: ColumnProfile, profile: DatasetProfile) -> list[Recommendation]:
    if profile.rows <= 1 or column.n_unique != 1 or column.missing_pct >= MISSING_DROP_COLUMN_PCT:
        return []
    evidence = {"count": profile.rows, "pct": 100.0, "rows": profile.rows, "estimated": False}
    return [
        Recommendation(
            f"constant:{column.name}", "constant", column.name, "low", evidence,
            [Option("drop_column", "Remove this column", "drop_column")], "drop_column",
            f"{column.name} has the same value in every row",
            f"Every filled row of {column.name} holds the same value, so it cannot explain any "
            "differences in the data.",
        )
    ]  # fmt: skip


def _personal(column: ColumnProfile, profile: DatasetProfile) -> list[Recommendation]:
    if column.semantic_type != "pii":
        return []
    evidence = {"count": 0, "pct": 0.0, "rows": profile.rows, "estimated": False}
    return [
        Recommendation(
            f"pii:{column.name}", "pii", column.name, "low", evidence, [], None,
            f"{column.name} looks like personal data",
            f"{column.name} looks like personal data (such as e-mail or phone). It is kept out of "
            "AI prompts and is not used as a number or category.",
        )
    ]  # fmt: skip


COLUMN_RULES = (_missing, _mixed_types, _outliers, _constant, _personal)


def build_recommendations(profile: DatasetProfile) -> list[Recommendation]:
    """All recommendations for one profiled dataset, most severe first."""
    found = _duplicates(profile)
    for column in profile.columns:
        for rule in COLUMN_RULES:
            found += rule(column, profile)
    return sorted(found, key=lambda rec: SEVERITY_ORDER[rec.severity])
