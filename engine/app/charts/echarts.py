"""Build small ECharts option dicts. Data is capped so the browser stays fast."""

from typing import Any

from app.jsonable import to_jsonable

MAX_POINTS = 500
MAX_CATEGORIES = 30


def _base(x_name: str | None, y_name: str | None) -> dict[str, Any]:
    return {
        "tooltip": {"trigger": "axis"},
        "grid": {"left": 60, "right": 24, "top": 40, "bottom": 60, "containLabel": True},
        "xAxis": {"name": x_name or "", "nameLocation": "middle", "nameGap": 34},
        "yAxis": {"name": y_name or "", "nameLocation": "middle", "nameGap": 50},
    }


def chart(chart_type: str, title: str, spec: dict[str, Any]) -> dict[str, Any]:
    return {"type": chart_type, "title": title, "spec": to_jsonable(spec)}


def bar(title: str, categories: list[Any], series: dict[str, list[Any]], x_name: str | None = None,
        y_name: str | None = None, horizontal: bool = False) -> dict[str, Any]:  # fmt: skip
    categories = [str(c) for c in categories[:MAX_CATEGORIES]]
    spec = _base(x_name, y_name)
    category_axis = {
        "type": "category",
        "data": categories,
        "axisLabel": {"interval": 0, "rotate": 30},
    }
    value_axis = {"type": "value"}
    if horizontal:
        spec["xAxis"], spec["yAxis"] = {**spec["xAxis"], **value_axis}, {**spec["yAxis"], **category_axis,
                                                                          "axisLabel": {}}  # fmt: skip
    else:
        spec["xAxis"], spec["yAxis"] = {**spec["xAxis"], **category_axis}, {
            **spec["yAxis"],
            **value_axis,
        }
    spec["legend"] = {"show": len(series) > 1, "top": 0}
    spec["series"] = [
        {"name": name, "type": "bar", "data": values[:MAX_CATEGORIES]}
        for name, values in series.items()
    ]
    return chart("bar", title, spec)


def line(title: str, x_values: list[Any], series: dict[str, list[Any]], x_name: str | None = None,
         y_name: str | None = None, dashed: tuple[str, ...] = ()) -> dict[str, Any]:  # fmt: skip
    spec = _base(x_name, y_name)
    spec["xAxis"] = {**spec["xAxis"], "type": "category", "data": [str(x) for x in x_values]}
    spec["yAxis"] = {**spec["yAxis"], "type": "value", "scale": True}
    spec["legend"] = {"show": len(series) > 1, "top": 0}
    spec["series"] = [
        {"name": name, "type": "line", "data": values, "showSymbol": len(values) < 60, "connectNulls": False,
         **({"lineStyle": {"type": "dashed"}} if name in dashed else {})}  # fmt: skip
        for name, values in series.items()
    ]
    return chart("line", title, spec)


def scatter(title: str, points: list[list[Any]], x_name: str, y_name: str,
            fit_line: list[list[float]] | None = None) -> dict[str, Any]:  # fmt: skip
    spec = _base(x_name, y_name)
    spec["tooltip"] = {"trigger": "item"}
    spec["xAxis"] = {**spec["xAxis"], "type": "value", "scale": True}
    spec["yAxis"] = {**spec["yAxis"], "type": "value", "scale": True}
    spec["series"] = [
        {"name": y_name, "type": "scatter", "symbolSize": 6, "data": points[:MAX_POINTS]}
    ]
    if fit_line:
        spec["series"].append(
            {"name": "fit", "type": "line", "data": fit_line, "showSymbol": False}
        )
    return chart("scatter", title, spec)


def histogram(title: str, counts: list[int], edges: list[float], x_name: str) -> dict[str, Any]:
    labels = [f"{edges[i]:.3g}–{edges[i + 1]:.3g}" for i in range(len(counts))]
    result = bar(title, labels, {"rows": counts}, x_name=x_name, y_name="rows")
    result["type"] = "histogram"
    result["spec"]["series"][0]["barCategoryGap"] = "2%"
    return result


def boxplot(title: str, groups: list[str], stats: list[list[float]], y_name: str) -> dict[str, Any]:
    spec = _base(None, y_name)
    spec["tooltip"] = {"trigger": "item"}
    spec["xAxis"] = {**spec["xAxis"], "type": "category", "data": groups[:MAX_CATEGORIES]}
    spec["yAxis"] = {**spec["yAxis"], "type": "value", "scale": True}
    spec["series"] = [{"name": y_name, "type": "boxplot", "data": stats[:MAX_CATEGORIES]}]
    return chart("boxplot", title, spec)
