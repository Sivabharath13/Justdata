"""Which free-text column to read, and which rows a "positive"/"negative" question is about.

Column names and values are data, never instructions; only names are matched here.
"""

import re

from app.repository import ColumnMeta

POSITIVE = r"\bpositive|\bprais|\bgood\b|\blove|\bliked?\b|\bhappy|\bsatisfied|\bpleased|\bpros\b|\bstrengths?"
NEGATIVE = (
    r"\bnegative|\bcomplain|\bbad\b|\bpoor\b|\bunhappy|dissatisf|\bissues?\b|\bproblems?\b"
    r"|\bcons\b|\bworst\b|\bdislike|\bweakness|\bangry|\bfrustrat"
)
TEXT_HINT = (
    r"review|comment|feedback|text|response|detail|body|opinion|remark|note|message|answer|verbatim"
)
OUTCOME_HINT = r"recommend|satisf|positive|sentiment|happy|promoter|liked|would_return|helpful"
RATING_HINT = r"rating|score|stars?|overall|nps|csat|satisfaction"
MAX_SCALE_VALUES = 11
MAX_RATINGS = 10


def detect_tone(question: str) -> str | None:
    positive = bool(re.search(POSITIVE, question))
    negative = bool(re.search(NEGATIVE, question))
    if positive == negative:
        return None
    return "positive" if positive else "negative"


def pick_text_column(mentioned: list[str], columns: list[ColumnMeta]) -> str | None:
    """The column the user named, else the one named like a review/comment, else the first."""
    if mentioned:
        return mentioned[0]
    free = [c.name for c in columns if c.semantic_type == "free_text"]
    hinted = [name for name in free if re.search(TEXT_HINT, name)]
    return (hinted or free or [None])[0]


def _is_scale(column: ColumnMeta) -> bool:
    return (
        column.dtype in ("int", "float")
        and column.semantic_type != "id"
        and 2 <= column.n_unique <= MAX_SCALE_VALUES
    )


def pick_focus(columns: list[ColumnMeta], tone: str | None) -> dict[str, str] | None:
    """A yes/no outcome column (recommend, satisfied...) or an overall rating marks the tone."""
    if tone is None:
        return None
    for column in columns:
        if column.n_unique == 2 and re.search(OUTCOME_HINT, column.name):
            return {"column": column.name, "kind": "binary", "tone": tone}
    for column in columns:
        if _is_scale(column) and re.search(RATING_HINT, column.name):
            return {"column": column.name, "kind": "rating", "tone": tone}
    return None


def rating_columns(columns: list[ColumnMeta], exclude: set[str]) -> list[str]:
    """Small whole-number scales (1-5, 1-10) that can show what the focus group scores higher."""
    return [c.name for c in columns if _is_scale(c) and c.name not in exclude][:MAX_RATINGS]
