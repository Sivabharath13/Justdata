"""Descriptive analysis: KPIs, group-by aggregates, top-N and time trends."""

from typing import Any

import pandas as pd

from app.charts import echarts
from app.methods.base import fmt, new_result, table

AGG_LABEL = {"sum": "total", "mean": "average", "median": "median", "count": "count",
             "max": "maximum", "min": "minimum"}  # fmt: skip


def run_descriptive(frame: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    target, group, date = params.get("target"), params.get("group"), params.get("date")
    agg = params.get("agg", "sum")
    top_n = params.get("top_n")
    result = new_result("descriptive")

    if target:
        values = frame[target].dropna().astype("float64")
        result["metrics"] = {
            f"total_{target}": float(values.sum()),
            f"average_{target}": float(values.mean()) if len(values) else None,
            f"median_{target}": float(values.median()) if len(values) else None,
            "rows": int(len(frame)),
        }
        result["findings"].append(
            f"Across {fmt(len(frame))} rows, {target} totals {fmt(float(values.sum()))} "
            f"with an average of {fmt(float(values.mean()) if len(values) else None)}."
        )

    if group:
        _group_breakdown(result, frame, target, group, agg, top_n)
    if date and (target or not group):
        _trend(result, frame, target, date, agg)
    return result


def _group_breakdown(result: dict[str, Any], frame: pd.DataFrame, target: str | None, group: str,
                     agg: str, top_n: int | None) -> None:  # fmt: skip
    if target:
        grouped = frame.groupby(group, dropna=False)[target].agg(["sum", "mean", "count"])
        grouped = grouped.sort_values(agg if agg in grouped.columns else "sum", ascending=False)
        label = AGG_LABEL.get(agg, agg)
        shown = grouped.head(top_n) if top_n else grouped
        output = shown.reset_index()
        output.columns = [group, f"total_{target}", f"average_{target}", "rows"]
        output["share_pct"] = (output[f"total_{target}"] / grouped["sum"].sum() * 100).round(2)
        result["tables"].append(table(f"{label.title()} {target} by {group}", output))
        metric_column = "sum" if agg not in grouped.columns else agg
        result["charts"].append(echarts.bar(
            f"{label.title()} {target} by {group}", shown.index.tolist(),
            {f"{label} {target}": shown[metric_column].round(4).tolist()}, group, target,
        ))  # fmt: skip
        leader = shown.index[0]
        share = output.loc[0, "share_pct"]
        share_text = f", {fmt(float(share))}% of the total" if metric_column == "sum" else ""
        result["findings"].append(
            f"{leader} has the highest {label} {target} ({fmt(float(shown.iloc[0][metric_column]))}){share_text}."
        )
        if len(grouped) > 1:
            last = grouped.index[-1]
            result["findings"].append(
                f"{last} is lowest at {fmt(float(grouped.iloc[-1][metric_column]))}."
            )
        result["code"] = f"df.groupby('{group}')['{target}'].agg(['sum', 'mean', 'count'])"
    else:
        counts = frame[group].value_counts(dropna=False)
        shown = counts.head(top_n) if top_n else counts
        output = shown.rename_axis(group).reset_index(name="rows")
        output["share_pct"] = (output["rows"] / counts.sum() * 100).round(2)
        result["tables"].append(table(f"Rows by {group}", output))
        result["charts"].append(echarts.bar(f"Rows by {group}", shown.index.tolist(),
                                            {"rows": shown.tolist()}, group, "rows"))  # fmt: skip
        result["findings"].append(
            f"The most common {group} is {shown.index[0]} with {fmt(int(shown.iloc[0]))} rows "
            f"({fmt(float(output.loc[0, 'share_pct']))}%)."
        )
        result["code"] = f"df['{group}'].value_counts()"


def _trend(
    result: dict[str, Any], frame: pd.DataFrame, target: str | None, date: str, agg: str
) -> None:
    dated = frame.dropna(subset=[date]).set_index(date).sort_index()
    if dated.empty:
        return
    span_days = (dated.index.max() - dated.index.min()).days
    freq, label = (
        ("D", "day") if span_days <= 92 else ("W", "week") if span_days <= 730 else ("MS", "month")
    )
    if target:
        how = "mean" if agg == "mean" else "sum"
        series = dated[target].astype("float64").resample(freq).agg(how)
        name = f"{AGG_LABEL.get(how, how)} {target}"
    else:
        series = dated.resample(freq).size().astype("float64")
        name = "rows"
    series = series.dropna()
    if len(series) < 2:
        return
    output = series.reset_index()
    output.columns = [label, name]
    output[label] = output[label].dt.date.astype(str)
    result["tables"].append(table(f"{name.title()} per {label}", output))
    result["charts"].append(echarts.line(f"{name.title()} per {label}", output[label].tolist(),
                                         {name: series.round(4).tolist()}, label, name))  # fmt: skip
    first, last = float(series.iloc[0]), float(series.iloc[-1])
    change = (last - first) / abs(first) * 100 if first else None
    result["metrics"][f"first_{label}"] = first
    result["metrics"][f"last_{label}"] = last
    result["metrics"][f"peak_{label}_value"] = float(series.max())
    if change is not None:
        result["metrics"]["change_pct"] = change
        direction = "up" if change > 0 else "down"
        result["findings"].append(
            f"{name.title()} went {direction} {fmt(abs(change))}% from the first {label} "
            f"({fmt(first)}) to the last ({fmt(last)})."
        )
    peak = series.idxmax()
    result["findings"].append(
        f"The peak {label} was {peak.date().isoformat()} at {fmt(float(series.max()))}."
    )
    result["metrics"][f"{label}s_covered"] = int(len(series))
    if not result["code"]:
        result["code"] = f"df.set_index('{date}')['{target}'].resample('{freq}').sum()"
