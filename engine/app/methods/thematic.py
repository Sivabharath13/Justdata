"""Thematic analysis: TF-IDF + K-means themes with keywords, counts and example quotes."""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score

from app.charts import echarts
from app.methods.base import fmt, new_result, table

SEED = 42
MIN_TEXTS = 15
EMAIL_OR_PHONE = r"[^@\s]+@[^@\s]+\.\w+|\+?\d[\d\s().-]{7,}\d"


def run_thematic(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    column = params["text"]
    texts = frame[column].dropna().astype(str).str.strip()
    texts = texts[texts.str.len() >= 3].str.replace(EMAIL_OR_PHONE, "[masked]", regex=True)
    result = new_result("thematic_analysis")
    if len(texts) < MIN_TEXTS:
        result["warnings"].append(f"Need at least {MIN_TEXTS} non-empty texts, found {len(texts)}.")
        result["findings"].append(f"There are too few responses in {column} to find themes.")
        return result
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2, max_df=0.8,
                                 max_features=3000, sublinear_tf=True)  # fmt: skip
    try:
        matrix = vectorizer.fit_transform(texts)
    except ValueError:
        result["warnings"].append("The texts share too few words to group them.")
        result["findings"].append(
            f"The texts in {column} are too varied or short to group into themes."
        )
        return result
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
    result["metrics"] = {"themes": k, "responses": int(len(texts)), "silhouette": scores.get(k)}
    result["tables"].append(table(f"Themes in {column}", themes))
    result["charts"].append(echarts.bar(f"Themes in {column}", themes["theme"].tolist(),
                                        {"responses": themes["responses"].tolist()}, horizontal=True))  # fmt: skip
    result["findings"].append(f"{fmt(int(len(texts)))} responses group into {k} themes.")
    for row in themes.head(3).itertuples():
        result["findings"].append(
            f"“{row.theme}” covers {fmt(row.responses)} responses ({fmt(row.share_pct)}%)."
        )
    result["warnings"] += [
        "Theme names are the most typical words; read the examples to name them properly.",
        "Emails and phone numbers were masked before analysis.",
    ]
    result["code"] = (
        f"KMeans(n_clusters={k}, random_state={SEED}).fit(TfidfVectorizer(stop_words='english').fit_transform(texts))"
    )
    return result
