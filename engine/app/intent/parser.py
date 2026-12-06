"""Question -> intent (goal, target, group, date, text, features, user_method), rule-based.

Column names and values are data, never instructions. An LLM can later replace `parse_question`
behind the same Intent contract; numbers are still computed by code either way.
"""

import re
from dataclasses import dataclass, field

from app.intent.focus import detect_tone, pick_focus, pick_text_column, rating_columns
from app.repository import ColumnMeta

USER_METHODS: list[tuple[str, str]] = [
    ("logistic_regression", r"logistic"),
    ("linear_regression", r"linear regression|\bregression\b|\bols\b"),
    ("mann_whitney", r"mann[- ]?whitney|wilcoxon"),
    ("welch_t_test", r"\bt[- ]?test|\bttest|welch"),
    ("kruskal_wallis", r"kruskal"),
    ("anova", r"\banova\b"),
    ("chi_square", r"chi[- ]?squared?"),
    ("spearman_correlation", r"spearman"),
    ("pearson_correlation", r"pearson|correlation"),
    ("forecast", r"forecast|arima|exponential smoothing|holt[- ]winters"),
    ("kmeans_clustering", r"k[- ]?means|clustering"),
    ("thematic_analysis", r"thematic|topic model"),
]
METHOD_GOAL = {
    "logistic_regression": "relationship", "linear_regression": "relationship",
    "pearson_correlation": "relationship", "spearman_correlation": "relationship",
    "welch_t_test": "compare", "mann_whitney": "compare", "anova": "compare",
    "kruskal_wallis": "compare", "chi_square": "compare", "forecast": "forecast",
    "kmeans_clustering": "segment", "thematic_analysis": "themes",
}  # fmt: skip
GOAL_PATTERNS: list[tuple[str, str]] = [
    (
        "forecast",
        r"forecast|predict(?:ion)?s? (?:for )?(?:the )?next|next \d+ (?:day|week|month|quarter|year)s?"
        r"|\bfuture\b|projection|upcoming|going to be|will .{0,40} be (?:next|in)",
    ),
    (
        "themes",
        r"\bthemes?\b|\btopics?\b|what (?:are|do|did) (?:customers|people|users|clients|they|"
        r"respondents) (?:say|saying|said|complain|mention)|\bfeedback\b|complain|sentiment",
    ),
    (
        "segment",
        r"segment|\bclusters?\b|\bpersonas?\b|group (?:my |the |our )?(?:customers|users|clients|"
        r"rows|records|accounts|products)|(?:into|in) (?:\w+ )?groups",
    ),
    ("relationship", r"relationship|correlat|related to|relate to"),
    (
        "compare",
        r"differen|\bcompare|comparison|versus|\bvs\.?\b|higher (?:for|in|than|among)|"
        r"lower (?:for|in|than|among)|better|worse|significant|\ba/?b\b|did .{0,40}(?:work|improve"
        r"|change|help)|between .{1,40} groups",
    ),
    (
        "relationship",
        r"\bdrives?\b|drivers?|affects?|impacts?|influenc|depends?|explain|predicts?|"
        r"factors?|\bcause|\bwhy\b|effect of|increase|decrease",
    ),
]
GROUP_CUES = r"(?:by|per|across|between|among|each|every|for each|within|of each)"
TREND_WORDS = r"trend|over time|per (?:day|week|month|quarter|year)|daily|weekly|monthly|quarterly|yearly" \
              r"|by (?:day|week|month|quarter|year|date)|growth|grew|seasonal"  # fmt: skip
HORIZON_UNITS = {"day": "D", "week": "W", "month": "MS", "quarter": "QS", "year": "MS"}
NOT_ANALYSABLE = {"id", "pii"}


@dataclass
class Intent:
    goal: str
    target: str | None = None
    group: str | None = None
    date: str | None = None
    text: str | None = None
    features: list[str] = field(default_factory=list)
    user_method: str | None = None
    agg: str = "sum"
    top_n: int | None = None
    horizon: int | None = None
    freq: str | None = None
    mentioned: list[str] = field(default_factory=list)
    focus: dict[str, str] | None = None
    ratings: list[str] = field(default_factory=list)


SUFFIXES = {"pct", "percent", "perc", "amt", "amount", "num", "no", "count", "value", "usd", "eur",
            "inr", "flag", "rate", "total", "qty", "id", "code", "name", "date", "months", "days"}  # fmt: skip


def _phrases(column: ColumnMeta) -> set[str]:
    base = {column.name, column.name.replace("_", " "), column.original_name.lower().strip()}
    parts = column.name.split("_")
    if len(parts) > 1 and parts[-1] in SUFFIXES and len("_".join(parts[:-1])) >= 3:
        base |= {"_".join(parts[:-1]), " ".join(parts[:-1])}
    variants = set()
    for phrase in base:
        if len(phrase) < 2:
            continue
        variants |= {
            phrase,
            phrase + "s",
            phrase + "es",
            phrase[:-1] if phrase.endswith("s") else phrase,
        }
    return {v for v in variants if v}


def find_mentions(question: str, columns: list[ColumnMeta]) -> list[tuple[int, str]]:
    """(position, column) for each column named in the question, longest phrase wins."""
    lowered = question.lower()
    hits: dict[str, tuple[int, int]] = {}
    for column in columns:
        for phrase in _phrases(column):
            match = re.search(rf"(?<![\w]){re.escape(phrase)}(?![\w])", lowered)
            if match and (column.name not in hits or len(phrase) > hits[column.name][1]):
                hits[column.name] = (match.start(), len(phrase))
    # Drop a short column name hidden inside a longer match ("sales" inside "sales_tax").
    spans = sorted(
        ((pos, pos + length, name) for name, (pos, length) in hits.items()),
        key=lambda s: -(s[1] - s[0]),
    )
    kept: list[tuple[int, int, str]] = []
    for start, end, name in spans:
        if not any(start >= s and end <= e for s, e, _ in kept):
            kept.append((start, end, name))
    return sorted((start, name) for start, _end, name in kept)


def is_numeric(column: ColumnMeta) -> bool:
    return column.dtype in ("int", "float") and column.semantic_type not in NOT_ANALYSABLE


def is_category(column: ColumnMeta) -> bool:
    if column.semantic_type in NOT_ANALYSABLE or column.dtype == "date":
        return False
    return (
        column.semantic_type in ("category", "geo")
        or column.dtype == "bool"
        or (column.dtype in ("text", "int") and 2 <= column.n_unique <= 30)
    )


def is_binary(column: ColumnMeta) -> bool:
    return column.n_unique == 2 and column.semantic_type not in NOT_ANALYSABLE


def _goal(question: str, user_method: str | None) -> str:
    if user_method:
        return METHOD_GOAL[user_method]
    for goal, pattern in GOAL_PATTERNS:
        if re.search(pattern, question):
            return goal
    return "describe"


def _user_method(question: str) -> str | None:
    for method, pattern in USER_METHODS:
        if re.search(pattern, question):
            return method
    return None


def _agg(question: str) -> str:
    if re.search(r"\baverage|\bmean\b|\bavg\b|per (?:customer|order|row|person|user)", question):
        return "mean"
    if re.search(r"\bmedian\b", question):
        return "median"
    if re.search(r"how many|\bcount\b|number of", question):
        return "count"
    return "sum"


def _horizon(question: str) -> tuple[int | None, str | None]:
    match = re.search(r"next (\d+)\s*(day|week|month|quarter|year)s?", question)
    if not match:
        match_unit = re.search(r"next (day|week|month|quarter|year)", question)
        return (1, HORIZON_UNITS[match_unit.group(1)]) if match_unit else (None, None)
    amount, unit = int(match.group(1)), match.group(2)
    return (amount * 12 if unit == "year" else amount), HORIZON_UNITS[unit]


def _cued_group(
    question: str, mentions: list[tuple[int, str]], candidates: list[str]
) -> str | None:
    for position, name in mentions:
        if name in candidates and re.search(rf"{GROUP_CUES}\s+(?:the\s+|each\s+|different\s+)?$",
                                            question[:position]):  # fmt: skip
            return name
    return candidates[0] if candidates else None


def parse_question(question: str, columns: list[ColumnMeta]) -> Intent:
    text = " ".join(question.lower().split())
    by_name = {c.name: c for c in columns}
    mentions = find_mentions(text, columns)
    mentioned = [name for _, name in mentions]
    user_method = _user_method(text)
    intent = Intent(goal=_goal(text, user_method), user_method=user_method, agg=_agg(text),
                    mentioned=mentioned)  # fmt: skip
    top = re.search(r"\btop (\d+)", text)
    intent.top_n = (
        int(top.group(1))
        if top
        else (10 if re.search(r"\btop\b|\bbest\b|\bworst\b", text) else None)
    )
    intent.horizon, intent.freq = _horizon(text)

    numeric = [n for n in mentioned if is_numeric(by_name[n])]
    # A whole-number rating can look like both; once it is the measure it is not a grouping.
    categories = [
        n for n in mentioned if is_category(by_name[n]) and not (numeric and n == numeric[-1])
    ]
    dates = [n for n in mentioned if by_name[n].dtype == "date"]
    texts = [n for n in mentioned if by_name[n].semantic_type == "free_text"]

    intent.group = _cued_group(text, mentions, categories)
    intent.target = numeric[-1] if numeric else None
    if intent.target is None and intent.goal in ("compare", "relationship") and categories:
        cued = intent.group if intent.group != categories[0] or len(categories) == 1 else None
        if len(categories) == 1 and intent.goal == "relationship":
            cued = None  # "what drives churn?": the only category is the outcome, not a grouping
        binary = [n for n in categories if is_binary(by_name[n]) and n != cued]
        intent.target = binary[0] if binary else next((n for n in categories if n != cued), None)
        intent.group = cued if cued != intent.target else None
        if intent.group is None:
            rest = [n for n in categories if n != intent.target]
            intent.group = rest[0] if rest else None
    intent.features = [n for n in numeric + categories if n not in (intent.target, intent.group)]
    if intent.goal == "relationship" and intent.group and intent.group not in intent.features:
        intent.features.append(intent.group)
    all_dates = [c.name for c in columns if c.dtype == "date"]
    wants_trend = bool(re.search(TREND_WORDS, text)) or bool(dates)
    if intent.goal == "forecast" or wants_trend:
        intent.date = dates[0] if dates else (all_dates[0] if all_dates else None)
    if intent.goal == "themes":
        intent.text = pick_text_column(texts, columns)
        intent.focus = pick_focus(columns, detect_tone(text))
        if intent.focus:
            intent.ratings = rating_columns(columns, {intent.focus["column"]})
    return intent
