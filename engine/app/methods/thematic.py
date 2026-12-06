"""Thematic analysis: TF-IDF + K-means themes with keywords, counts and example quotes.

With a focus ("why do customers give positive feedback?") it reads only those responses and
compares them with the rest: phrases they use more often, and 1-5 style scores they rate higher.
"""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer, TfidfVectorizer
from sklearn.metrics import silhouette_score

from app.charts import echarts
from app.methods.base import fmt, new_result, table

SEED = 42
MIN_TEXTS = 15
EMAIL_OR_PHONE = r"[^@\s]+@[^@\s]+\.\w+|\+?\d[\d\s().-]{7,}\d"
MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
# Scraped reviews carry bylines: "J Smith (United Kingdom) 18th August 2024", "Trip Verified |".
DATELINE = rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTHS}\.?,?\s+\d{{4}}\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b"
BOILERPLATE = r"\(\s*[^()]{1,40}\)|(?:✅\s*)?\b(?:trip|not)\s+verified\b\s*\|?|\bverified (?:review|purchase)\b"
STOP_WORDS = sorted(
    ENGLISH_STOP_WORDS
    | {"january", "february", "march", "april", "june", "july", "august", "september",
       "october", "november", "december", "verified", "trip", "review", "reviews"}
)  # fmt: skip
WORDS = r"(?u)\b[^\W\d_]{3,}\b"  # letters only: no years, prices or ids as "themes"
POSITIVE_VALUES = {"1", "1.0", "true", "yes", "y", "recommended", "positive", "promoter"}
TOP_PHRASES = 10
GLUED_LABEL = r"^[A-Z][A-Za-z &]{1,30}[a-z][A-Z0-9]"  # "RouteLondon to Basel", "AircraftA350"
MAX_FORM_LINE = 80
MAX_FORM_WORDS = 5  # repeated short lines are form fields; repeated sentences are answers
BIGRAM_COVERAGE = 0.6


def drop_boilerplate_lines(texts: pd.Series) -> pd.Series:
    """Remove scraped form lines: ones repeated across many texts, and glued "LabelValue" lines.

    Review exports append "Seat Comfort / 12345 / Recommendedyes"; left in, they become the
    "themes" and leak the answer ("recommendedyes") into the comparison.
    """
    if not texts.str.contains("\n").any():
        return texts
    lines = texts.str.split(r"\s*\n\s*").explode().str.strip()
    counts = lines.value_counts()
    repeated = set(counts[counts >= max(3, len(texts) // 100)].index)
    short = lines.str.split().str.len().le(MAX_FORM_WORDS)
    glued = lines.str.len().lt(MAX_FORM_LINE) & lines.str.contains(GLUED_LABEL, regex=True)
    keep = lines.ne("") & ~(lines.isin(repeated) & short) & ~glued
    return lines[keep].groupby(level=0).agg(" ".join).reindex(texts.index, fill_value="")


def clean_texts(series: pd.Series) -> pd.Series:
    texts = drop_boilerplate_lines(series.dropna().astype(str))
    texts = texts.str.replace(EMAIL_OR_PHONE, " ", regex=True)
    texts = texts.str.replace(DATELINE, " ", regex=True, case=False)
    texts = texts.str.replace(BOILERPLATE, " ", regex=True, case=False)
    texts = texts.str.replace(r"\s+", " ", regex=True).str.strip()
    return texts[texts.str.len() >= 3]


def focus_mask(frame: pd.DataFrame, focus: dict[str, str]) -> tuple[pd.Series, str]:
    """Rows in the focus group, and a plain label for them."""
    column, tone = focus["column"], focus["tone"]
    values = frame[column]
    if focus["kind"] == "binary":
        known = values.notna()
        positive = values.astype(str).str.strip().str.lower().isin(POSITIVE_VALUES) & known
        mask = positive if tone == "positive" else known & ~positive
        return mask, f"{column} = {'yes' if tone == 'positive' else 'no'}"
    numbers = pd.to_numeric(values, errors="coerce")
    low, high = numbers.min(), numbers.max()
    if tone == "positive":
        cut = high - (high - low) * 0.25
        return numbers >= cut, f"{column} of {fmt(float(cut))} or more"
    cut = low + (high - low) * 0.25
    return numbers <= cut, f"{column} of {fmt(float(cut))} or less"


def _themes(texts: pd.Series) -> tuple[pd.DataFrame, int, float | None] | None:
    vectorizer = TfidfVectorizer(stop_words=STOP_WORDS, token_pattern=WORDS, ngram_range=(1, 2),
                                 min_df=2, max_df=0.6, max_features=3000, sublinear_tf=True)  # fmt: skip
    try:
        matrix = vectorizer.fit_transform(texts)
    except ValueError:
        return None
    terms = np.array(vectorizer.get_feature_names_out())
    upper = min(8, max(2, len(texts) // 10))
    scores = {}
    for k in range(2, upper + 1):
        labels = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit_predict(matrix)
        if len(set(labels)) > 1:
            scores[k] = float(silhouette_score(matrix, labels, random_state=SEED))
    k = max(scores, key=scores.get) if scores else 2
    model = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(matrix)
    rows = []
    for theme in range(k):
        members = np.where(model.labels_ == theme)[0]
        centroid = model.cluster_centers_[theme]
        keywords = terms[np.argsort(centroid)[::-1][:5]].tolist()
        closest = members[np.argsort(-(matrix[members] @ centroid))[:2]]
        rows.append({"theme": " / ".join(keywords[:3]), "keywords": ", ".join(keywords),
                     "responses": len(members), "share_pct": round(len(members) / len(texts) * 100, 1),
                     "example": " | ".join(texts.iloc[closest].str.slice(0, 160).tolist())})  # fmt: skip
    themes = pd.DataFrame(rows).sort_values("responses", ascending=False).reset_index(drop=True)
    return themes, k, scores.get(k)


def _distinct(phrases: pd.DataFrame) -> list[str]:
    """One phrase per idea: "customer service" replaces "customer" when it covers most of its uses."""
    share = dict(zip(phrases["phrase"], phrases["focus_pct"], strict=True))
    kept: list[str] = []
    for term in phrases["phrase"]:
        words = set(term.split())
        overlap = [o for o in kept if words <= set(o.split()) or set(o.split()) <= words]
        if not overlap:
            kept.append(term)
            continue
        shorter = overlap[0]
        if len(overlap) == 1 and len(words) > len(shorter.split()):
            if share[term] >= share[shorter] * BIGRAM_COVERAGE and term not in kept:
                kept[kept.index(shorter)] = term
    return kept


def contrast_phrases(focus: pd.Series, others: pd.Series) -> pd.DataFrame:
    """Phrases the focus group uses more often than everyone else (share of responses)."""
    vectorizer = CountVectorizer(binary=True, stop_words=STOP_WORDS, token_pattern=WORDS,
                                 ngram_range=(1, 2), min_df=max(3, len(focus) // 50))  # fmt: skip
    try:
        vectorizer.fit(focus)
    except ValueError:
        return pd.DataFrame()
    terms = vectorizer.get_feature_names_out()
    share_in = np.asarray(vectorizer.transform(focus).mean(axis=0)).ravel() * 100
    share_out = np.asarray(vectorizer.transform(others).mean(axis=0)).ravel() * 100
    frame = pd.DataFrame({"phrase": terms, "focus_pct": share_in.round(1),
                          "others_pct": share_out.round(1)})  # fmt: skip
    frame["gap_pts"] = (frame["focus_pct"] - frame["others_pct"]).round(1)
    frame = frame[(frame["focus_pct"] >= 5) & (frame["gap_pts"] > 0)]
    frame = frame.sort_values("gap_pts", ascending=False)
    keep = _distinct(frame)[:TOP_PHRASES]
    return frame.set_index("phrase").loc[keep].reset_index()


def rating_gaps(
    frame: pd.DataFrame, mask: pd.Series, ratings: list[str], tone: str
) -> pd.DataFrame:
    rows = []
    for column in ratings:
        numbers = pd.to_numeric(frame[column], errors="coerce")
        inside, outside = numbers[mask].dropna(), numbers[~mask].dropna()
        if len(inside) >= MIN_TEXTS and len(outside) >= MIN_TEXTS:
            rows.append({"score": column, "focus_avg": round(float(inside.mean()), 2),
                         "others_avg": round(float(outside.mean()), 2), "answered": int(len(inside))})  # fmt: skip
    if not rows:
        return pd.DataFrame()
    gaps = pd.DataFrame(rows)
    gaps["gap"] = (gaps["focus_avg"] - gaps["others_avg"]).round(2)
    return gaps.sort_values("gap", ascending=tone == "negative").reset_index(drop=True)


def _focus_findings(tone: str, label: str, counts: tuple[int, int], phrases: pd.DataFrame,
                    gaps: pd.DataFrame) -> list[str]:  # fmt: skip
    inside, total = counts
    findings = []
    if not phrases.empty:
        top = ", ".join(f"“{p}”" for p in phrases["phrase"].head(4))
        findings.append(f"{tone.capitalize()} responses ({fmt(inside)} of {fmt(total)}, {label}) "
                        f"stand out for {top}.")  # fmt: skip
        first = phrases.iloc[0]
        findings.append(f"“{first.phrase}” appears in {fmt(first.focus_pct)}% of {tone} responses "
                        f"vs {fmt(first.others_pct)}% of the others.")  # fmt: skip
    if not gaps.empty:
        best = gaps.iloc[0]
        findings.append(f"The biggest score gap is {best.score}: {fmt(best.focus_avg)} for {tone} "
                        f"responses vs {fmt(best.others_avg)} for the others.")  # fmt: skip
    return findings


def _add_focus(result: dict[str, Any], frame: pd.DataFrame, params: dict[str, Any],
               texts: pd.Series) -> pd.Series:  # fmt: skip
    """Narrow to the focus group and add the comparison evidence. Returns the texts to theme."""
    focus = params["focus"]
    mask, label = focus_mask(frame, focus)
    mask = mask.reindex(frame.index, fill_value=False).fillna(False).astype(bool)
    inside = texts[mask.reindex(texts.index, fill_value=False)]
    others = texts.drop(inside.index)
    if len(inside) < MIN_TEXTS or len(others) < MIN_TEXTS:
        result["warnings"].append(
            f"Too few {focus['tone']} responses ({label}) to compare; themes use all responses."
        )
        return texts
    tone = focus["tone"]
    phrases = contrast_phrases(inside, others)
    gaps = rating_gaps(frame, mask, params.get("ratings") or [], tone)
    if not phrases.empty:
        result["tables"].append(table(f"Phrases that set {tone} responses apart", phrases,
                                      note="Share of responses that use each phrase at least once."))  # fmt: skip
        result["charts"].append(echarts.bar(f"Phrases in {tone} responses vs the rest (%)",
                                            phrases["phrase"].tolist(),
                                            {tone: phrases["focus_pct"].tolist(),
                                             "others": phrases["others_pct"].tolist()}, horizontal=True))  # fmt: skip
    if not gaps.empty:
        result["tables"].append(table(f"Average scores: {tone} responses vs the rest", gaps))
        result["charts"].append(echarts.bar(f"Average scores: {tone} vs the rest", gaps["score"].tolist(),
                                            {tone: gaps["focus_avg"].tolist(),
                                             "others": gaps["others_avg"].tolist()}, horizontal=True))  # fmt: skip
    result["metrics"].update(
        {"focus_responses": int(len(inside)), "other_responses": int(len(others))}
    )
    result["findings"] += _focus_findings(tone, label, (len(inside), len(texts)), phrases, gaps)
    result["warnings"].append(f"{tone.capitalize()} responses were taken as rows with {label}.")
    return inside


def run_thematic(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    column = params["text"]
    texts = clean_texts(frame[column])
    result = new_result("thematic_analysis")
    if len(texts) < MIN_TEXTS:
        result["warnings"].append(f"Need at least {MIN_TEXTS} non-empty texts, found {len(texts)}.")
        result["findings"].append(f"There are too few responses in {column} to find themes.")
        return result
    total = len(texts)
    if params.get("focus"):
        texts = _add_focus(result, frame, params, texts)
    themed = _themes(texts)
    if themed is None:
        result["warnings"].append("The texts share too few words to group them.")
        result["findings"].append(
            f"The texts in {column} are too varied or short to group into themes."
        )
        return result
    themes, k, silhouette = themed
    scope = f"{params['focus']['tone']} responses" if len(texts) < total else "responses"
    result["metrics"].update({"themes": k, "responses": int(total), "themed": int(len(texts)),
                              "silhouette": silhouette})  # fmt: skip
    result["tables"].append(table(f"Themes in {scope} ({column})", themes))
    result["charts"].append(echarts.bar(f"Themes in {scope}", themes["theme"].tolist(),
                                        {"responses": themes["responses"].tolist()}, horizontal=True))  # fmt: skip
    result["findings"].append(f"{fmt(int(len(texts)))} {scope} group into {k} themes.")
    for row in themes.head(3).itertuples():
        result["findings"].append(
            f"Theme “{row.theme}” covers {fmt(row.responses)} {scope} ({fmt(row.share_pct)}%)."
        )
    result["warnings"] += [
        "Theme names are the most typical words; read the examples to name them properly.",
        "Emails, phone numbers, dates and review bylines were removed before analysis.",
    ]
    result["code"] = (
        f"KMeans(n_clusters={k}, random_state={SEED}).fit(TfidfVectorizer(stop_words='english').fit_transform(texts))"
    )
    return result
