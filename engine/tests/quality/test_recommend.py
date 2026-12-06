"""Recommendation rules on tiny hand-checked frames."""

import pandas as pd

from app.ingest.types import infer_types
from app.profile.profiler import DatasetProfile, profile_dataframe
from app.quality.recommend import Recommendation, build_recommendations


def _profile(frame: pd.DataFrame) -> DatasetProfile:
    typed, dtypes, shares = infer_types(frame.astype("string"))
    return profile_dataframe(typed, list(frame.columns), dtypes, shares)


def _by_key(frame: pd.DataFrame) -> dict[str, Recommendation]:
    return {rec.check_key: rec for rec in build_recommendations(_profile(frame))}


def _clean(rows: int = 20) -> pd.DataFrame:
    return pd.DataFrame({
        "region": ["North", "South"] * (rows // 2),
        "price": [10 + (i * 7 % 13) + i / 4 for i in range(rows)],  # not a running row number
    })  # fmt: skip


def test_clean_data_has_no_recommendations() -> None:
    assert build_recommendations(_profile(_clean())) == []


def test_duplicates_counted_exactly() -> None:
    frame = pd.concat([_clean(), _clean().head(3)], ignore_index=True)  # 23 rows, 3 copies
    rec = _by_key(frame)["duplicates"]
    assert rec.evidence == {"count": 3, "pct": 13.0, "rows": 23, "estimated": False}
    assert rec.severity == "high"
    assert [o.action for o in rec.options] == ["drop_duplicate_rows"]


def test_missing_numeric_offers_fills_and_suggests_median() -> None:
    frame = _clean()
    frame.loc[[0, 1, 2], "price"] = None  # 3 of 20 = 15%
    rec = _by_key(frame)["missing:price"]
    assert rec.evidence["count"] == 3 and rec.evidence["pct"] == 15.0
    assert [o.key for o in rec.options] == ["fill_median", "fill_mean", "drop_rows"]
    assert rec.suggested == "fill_median"
    assert rec.severity == "low"


def test_missing_text_offers_unknown_and_mode() -> None:
    frame = _clean()
    frame.loc[range(5), "region"] = None  # 25%
    rec = _by_key(frame)["missing:region"]
    assert [o.key for o in rec.options] == ["fill_unknown", "fill_mode", "drop_rows"]
    assert rec.severity == "medium"


def test_mostly_missing_suggests_dropping_the_column() -> None:
    frame = _clean()
    frame["notes"] = [None] * 15 + ["a", "b", "c", "d", "e"]  # 75% missing
    rec = _by_key(frame)["missing:notes"]
    assert rec.suggested == "drop_column" and rec.severity == "high"
    assert "drop_column" in [o.key for o in rec.options]


def test_all_null_column_can_only_be_dropped() -> None:
    frame = _clean()
    frame["empty"] = [None] * 20
    rec = _by_key(frame)["missing:empty"]
    assert [o.key for o in rec.options] == ["drop_column"]
    assert rec.evidence["count"] == 20


def test_mixed_types_counts_the_text_values() -> None:
    frame = _clean()
    frame["score"] = [str(i) for i in range(14)] + [
        "n/a",
        "none",
        "?",
        "x",
        "-",
        "tbd",
    ]  # 70% numbers
    rec = _by_key(frame)["mixed_types:score"]
    assert rec.evidence["count"] == 6
    assert rec.options[0].action == "convert_to_number"


def test_outliers_use_the_profiler_iqr_count() -> None:
    frame = _clean()
    frame.loc[0, "price"] = 10_000.0
    rec = _by_key(frame)["outliers:price"]
    assert rec.evidence["count"] == 1
    assert rec.options[0].params == {"k": 1.5}


def test_constant_column() -> None:
    frame = _clean()
    frame["country"] = "UK"
    assert _by_key(frame)["constant:country"].suggested == "drop_column"


def test_identifiers_and_personal_data_get_no_value_fixes() -> None:
    frame = _clean()
    frame["email"] = [f"user{i}@example.com" for i in range(16)] + [None] * 4
    found = _by_key(frame)
    assert [o.key for o in found["missing:email"].options] == ["drop_rows"]
    assert found["pii:email"].options == [] and found["pii:email"].suggested is None


def test_unicode_headers_and_tiny_frames() -> None:
    frame = pd.DataFrame({"prix_€": ["1", None], "région": ["a", "a"]})
    keys = {rec.check_key for rec in build_recommendations(_profile(frame))}
    assert "missing:prix_€" in keys and "constant:région" in keys
    assert build_recommendations(_profile(pd.DataFrame({"a": ["1"]}))) == []
    assert build_recommendations(_profile(pd.DataFrame({"a": pd.Series([], dtype="string")}))) == []


def test_sampled_counts_are_scaled_and_marked() -> None:
    profile = _profile(_clean())
    profile.columns[1].stats["missing"] = 10
    profile.columns[1].missing_pct = 50.0
    profile.rows, profile.sampled_rows = 200, 20
    rec = {r.check_key: r for r in build_recommendations(profile)}["missing:price"]
    assert rec.evidence == {"count": 100, "pct": 50.0, "rows": 200, "estimated": True}
    assert "about 100 of 200 rows" in rec.explanation


def test_most_severe_first_and_keys_stable() -> None:
    frame = pd.concat([_clean(), _clean().head(3)], ignore_index=True)
    frame["country"] = "UK"
    first = build_recommendations(_profile(frame))
    again = build_recommendations(_profile(frame))
    assert first[0].severity == "high"
    assert [r.check_key for r in first] == [r.check_key for r in again]
