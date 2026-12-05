"""Turn a small DataFrame into what ingest would store: typed frame + column metadata."""

import pandas as pd

from app.ingest.types import infer_types
from app.profile.profiler import profile_dataframe
from app.repository import ColumnMeta


def typed_with_meta(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[ColumnMeta]]:
    typed, dtypes, shares = infer_types(frame.astype("string"))
    profile = profile_dataframe(typed, list(frame.columns), dtypes, shares)
    meta = [
        ColumnMeta(c.name, c.original_name, c.dtype, c.semantic_type, c.n_unique, c.missing_pct)
        for c in profile.columns
    ]
    return typed, meta
