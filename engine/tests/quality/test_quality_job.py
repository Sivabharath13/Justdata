"""The quality (re-check) job: payload, registration, and re-profiling a stored table."""

import pandas as pd
import pytest

from app.config import Settings
from app.ingest.types import infer_types
from app.jobs.analyze import restore_types
from app.jobs.handlers import build_handlers
from app.jobs.payloads import QualityPayloadV1, parse_payload
from app.jobs.quality import profile_stored
from app.jobs.types import ErrorCode, JobFailed
from app.profile.profiler import profile_dataframe
from app.quality.recommend import build_recommendations
from app.repository import ColumnMeta


def test_quality_payload() -> None:
    assert parse_payload("quality", '{"v": 1}') == QualityPayloadV1(v=1)
    for raw in ('{"v": 2}', '{"v": 1, "column": "age"}', "{}"):
        with pytest.raises(JobFailed) as failure:
            parse_payload("quality", raw)
        assert failure.value.code == ErrorCode.INVALID_PAYLOAD


def test_quality_handler_is_registered_in_production() -> None:
    assert "quality" in build_handlers(Settings(app_env="production"))


def test_recheck_finds_what_ingest_found() -> None:
    raw = pd.DataFrame({
        "region": ["North", "South", None, "North", "South"] * 4,
        "score": [str(i * 3 % 11) for i in range(14)] + ["n/a", "?", "x", "-", "tbd", "none"],
        "paid": ["true", "false"] * 10,
    }).astype("string")  # fmt: skip
    typed, dtypes, shares = infer_types(raw)
    at_ingest = profile_dataframe(typed, list(raw.columns), dtypes, shares)
    columns = [ColumnMeta(c.name, c.original_name, c.dtype, c.semantic_type, c.n_unique, c.missing_pct)
               for c in at_ingest.columns]  # fmt: skip
    # What MySQL hands back: bools as 0/1, text as text.
    stored = typed.assign(paid=typed["paid"].astype("Int64"))
    recheck = profile_stored(restore_types(stored, columns), columns)
    keys = [r.check_key for r in build_recommendations(at_ingest)]
    assert keys == [r.check_key for r in build_recommendations(recheck)]
    assert {"missing:region", "mixed_types:score"} <= set(keys)
