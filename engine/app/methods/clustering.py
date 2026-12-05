"""Segmentation: scale numeric columns, K-means with k chosen by silhouette, readable profiles."""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from app.charts import echarts
from app.methods.base import assumption, fmt, new_result, table

SEED = 42
MAX_FIT_ROWS = 20_000


def run_clustering(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    features = params["features"]
    data = frame[features].dropna().astype("float64")
    result = new_result("kmeans_clustering")
    if len(features) < 2 or len(data) < 20:
        result["warnings"].append(
            "Clustering needs at least 2 numeric columns and 20 complete rows."
        )
        result["findings"].append("There is not enough numeric data to find segments.")
        return result
    scaled = StandardScaler().fit_transform(data)
    sample = scaled if len(scaled) <= MAX_FIT_ROWS else scaled[
        np.random.default_rng(SEED).choice(len(scaled), MAX_FIT_ROWS, replace=False)]  # fmt: skip
    scores = {}
    for k in range(2, min(8, len(sample) - 1) + 1):
        labels = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit_predict(sample)
        scores[k] = float(
            silhouette_score(sample, labels, sample_size=min(5000, len(sample)), random_state=SEED)
        )
    k = int(params.get("k") or max(scores, key=scores.get))
    model = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(scaled)
    labels = model.labels_
    profile = data.assign(segment=labels + 1).groupby("segment").agg(["mean"]).droplevel(1, axis=1)
    sizes = pd.Series(labels + 1).value_counts().sort_index()
    profile.insert(0, "rows", sizes.values)
    profile.insert(1, "share_pct", (sizes.values / len(labels) * 100).round(1))
    overall_row = pd.DataFrame(
        [[len(labels), 100.0, *data.mean().tolist()]], columns=profile.columns, index=["all rows"]
    )
    profile = pd.concat([profile, overall_row])
    profile.index.name = "segment"
    overall = data.mean()
    result["metrics"] = {
        "segments": k,
        "silhouette": scores.get(k),
        "rows_clustered": int(len(data)),
    }
    result["assumptions"] = [
        assumption("scaled_features", True, "Columns standardised (mean 0, sd 1) before clustering"),
        assumption("separation", (scores.get(k) or 0) >= 0.25,
                   f"Silhouette = {fmt(scores.get(k), 2)} (≥ 0.25 means reasonably distinct segments)"),
    ]  # fmt: skip
    result["tables"].append(table("Segment profiles (column averages)", profile.reset_index()))
    result["tables"].append(table("Choosing the number of segments",
                                  pd.DataFrame({"k": list(scores), "silhouette": list(scores.values())})))  # fmt: skip
    points = PCA(n_components=2, random_state=SEED).fit_transform(scaled)
    step = max(1, len(points) // 500)
    spec = echarts.scatter("Segments (2-D projection)", [], "component 1", "component 2")
    spec["spec"]["legend"] = {"top": 0}
    spec["spec"]["series"] = [
        {"name": f"segment {s + 1}", "type": "scatter", "symbolSize": 6,
         "data": points[::step][labels[::step] == s].round(4).tolist()}
        for s in range(k)
    ]  # fmt: skip
    result["charts"].append(spec)
    result["findings"].append(
        f"The rows fall into {k} segments (silhouette {fmt(scores.get(k), 2)}, based on "
        f"{len(features)} numeric columns)."
    )
    for segment, row in profile.drop(index="all rows").iterrows():
        distinct = (row[features] - overall) / overall.replace(0, np.nan)
        column = distinct.abs().idxmax()
        word = "higher" if distinct[column] > 0 else "lower"
        result["findings"].append(
            f"Segment {segment} ({fmt(float(row['share_pct']))}% of rows) has {word} {column} "
            f"than average ({fmt(float(row[column]))} vs {fmt(float(overall[column]))})."
        )
    result["code"] = (
        f"KMeans(n_clusters={k}, n_init=10, random_state={SEED}).fit(StandardScaler().fit_transform(X))"
    )
    return result
