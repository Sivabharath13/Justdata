"""Tools the LLM brain calls. Code computes every number; the LLM only sees previews.

Each table/chart a tool makes gets an id (T1, C1) so the final answer can pick what to show.
PII columns are removed before SQL/Python see the data; previews are masked and truncated.
"""

from typing import Any

import pandas as pd

from app.charts import echarts
from app.clean.cleaner import clean_for_analysis
from app.intent.parser import METHOD_GOAL, Intent
from app.llm.brief import mask
from app.llm.knowledge import method_guide
from app.llm.sql_tool import SqlTool
from app.methods.base import table as make_table
from app.methods.registry import METHODS
from app.repository import ColumnMeta
from app.router.router import check_method, method_params
from app.sandbox.runner import run_python

PREVIEW_ROWS = 20
MAX_CELL_CHARS = 200
CHART_TYPES = ("bar", "line", "scatter")
TOOL_ERRORS = (ValueError, KeyError, TypeError, IndexError, ZeroDivisionError)


def _spec(
    name: str, description: str, properties: dict[str, Any], required: list[str]
) -> dict[str, Any]:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required},
    }}  # fmt: skip


COLUMN = {"type": "string", "description": "exact column name from the profile"}
METHOD = {"type": "string", "enum": sorted(METHODS)}
METHOD_ARGS = {
    "method": METHOD, "target": COLUMN, "group": COLUMN, "date": COLUMN, "text": COLUMN,
    "features": {"type": "array", "items": {"type": "string"}},
}  # fmt: skip
TOOL_SPECS = [
    _spec("method_guide", "Knowledge: when to use each method, what it needs, its assumptions.",
          {"method": {"type": "string"}}, []),
    _spec("past_analyses", "Memory: earlier questions and answers on this dataset.", {}, []),
    _spec("validate_method", "Check whether a method fits this data before running it.", METHOD_ARGS, ["method"]),
    _spec("run_method", "Run a tested statistical method (cleans the columns used, checks assumptions).",
          {**METHOD_ARGS, "horizon": {"type": "integer"}, "agg": {"type": "string", "enum": ["sum", "mean", "count"]},
           "top_n": {"type": "integer"}}, ["method"]),
    _spec("run_sql", "One read-only SQLite SELECT over table `data`.",
          {"sql": {"type": "string"}, "title": {"type": "string"}}, ["sql", "title"]),
    _spec("run_python", "Run pandas/scipy/statsmodels code in a sandbox on DataFrame `df`; set `result`.",
          {"code": {"type": "string"}, "title": {"type": "string"}}, ["code", "title"]),
    _spec("make_chart", "Chart a table a tool returned.",
          {"table_id": {"type": "string"}, "chart_type": {"type": "string", "enum": list(CHART_TYPES)},
           "x": {"type": "string"}, "y": {"type": "array", "items": {"type": "string"}},
           "title": {"type": "string"}}, ["table_id", "chart_type", "x", "y", "title"]),
    _spec("final_answer", "Deliver the answer. Call once, at the end.", {
        "answer": {"type": "string", "description": "1-2 sentences: the direct answer"},
        "key_points": {"type": "array", "items": {"type": "string"}, "description": "evidence, one per item"},
        "method": {"type": "object", "properties": {
            "chosen": {"type": "string"}, "considered": {"type": "array", "items": {"type": "string"}},
            "why": {"type": "string"}, "user_method": {"type": "string"},
            "verdict": {"type": "string", "enum": ["suitable", "caveats", "not_suitable"]}}},
        "data_quality": {"type": "array", "items": {"type": "string"}},
        "assumptions": {"type": "array", "items": {"type": "string"}},
        "caveats": {"type": "array", "items": {"type": "string"}},
        "follow_ups": {"type": "array", "items": {"type": "string"}},
        "show": {"type": "array", "items": {"type": "string"}, "description": "table/chart ids to show"},
    }, ["answer", "key_points", "method"]),
]  # fmt: skip


def _cell(value: Any) -> Any:
    if isinstance(value, str):
        value = mask(value)
        return value if len(value) <= MAX_CELL_CHARS else value[:MAX_CELL_CHARS] + "..."
    return value


def _scalar(value: Any) -> bool:
    return value is None or isinstance(value, str | int | float | bool)


def result_frame(value: Any) -> pd.DataFrame | None:
    """Sandbox results that read as a table, so the report can show them and charts can use them.

    A DataFrame, {"label": number, ...}, {"group": {"label": number}}, or a list of records.
    """
    if isinstance(value, dict) and value.get("type") == "table":
        return pd.DataFrame(value["rows"], columns=value["columns"])
    if isinstance(value, list) and value and all(isinstance(r, dict) for r in value):
        if all(_scalar(v) for r in value for v in r.values()):
            return pd.DataFrame(value)
    if not isinstance(value, dict) or len(value) < 2:
        return None
    if all(_scalar(v) for v in value.values()):
        return pd.DataFrame({"item": [str(k) for k in value], "value": list(value.values())})
    if all(isinstance(v, dict) and all(_scalar(x) for x in v.values()) for v in value.values()):
        return pd.DataFrame(value).rename_axis("item").reset_index()
    return None


class Toolbox:
    def __init__(self, frame: pd.DataFrame, columns: list[ColumnMeta], history: list[dict[str, Any]],
                 sandbox_timeout: int = 20, sandbox_memory_mb: int = 1024) -> None:  # fmt: skip
        self.frame = frame
        self.meta = {c.name: c for c in columns if c.name in frame.columns}
        pii = [name for name, c in self.meta.items() if c.semantic_type == "pii"]
        self.safe_frame = frame.drop(columns=pii)
        self.history = history
        self.sandbox = (sandbox_timeout, sandbox_memory_mb)
        self._sql: SqlTool | None = None
        self.tables: dict[str, dict[str, Any]] = {}
        self.charts: dict[str, dict[str, Any]] = {}
        self.runs: list[dict[str, Any]] = []
        self.cleaning: list[dict[str, Any]] = []
        self.steps: list[str] = []
        self.code: list[str] = []
        self.evidence: list[Any] = []

    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        handler = getattr(self, f"tool_{name}", None)
        if handler is None:
            return {"ok": False, "error": f"Unknown tool {name}."}
        try:
            return handler(**args)
        except TypeError as error:
            return {"ok": False, "error": f"Bad arguments: {error}"}
        except TOOL_ERRORS as error:
            return {"ok": False, "error": f"{type(error).__name__}: {error}"}

    def close(self) -> None:
        if self._sql is not None:
            self._sql.close()

    # --- bookkeeping -------------------------------------------------------------------------
    def _add_table(self, table: dict[str, Any]) -> str:
        table_id = f"T{len(self.tables) + 1}"
        self.tables[table_id] = table
        self.evidence.append(table["rows"])
        return table_id

    def _add_chart(self, chart: dict[str, Any]) -> str:
        chart_id = f"C{len(self.charts) + 1}"
        self.charts[chart_id] = chart
        return chart_id

    def _preview(self, table_id: str) -> dict[str, Any]:
        table = self.tables[table_id]
        return {"id": table_id, "title": table["title"], "columns": table["columns"],
                "rows": [[_cell(v) for v in row] for row in table["rows"][:PREVIEW_ROWS]],
                "total_rows": len(table["rows"]), "note": table.get("note")}  # fmt: skip

    def _intent(self, method: str, args: dict[str, Any]) -> Intent:
        named = [args.get(k) for k in ("target", "group", "date", "text")] + list(
            args.get("features") or []
        )
        unknown = [c for c in named if c and c not in self.meta]
        if unknown:
            raise KeyError(f"Unknown column(s): {', '.join(unknown)}. Use names from the profile.")
        if method not in METHODS:
            raise KeyError(f"Unknown method {method}.")
        return Intent(goal=METHOD_GOAL.get(method, "describe"), target=args.get("target"),
                      group=args.get("group"), date=args.get("date"), text=args.get("text"),
                      features=list(args.get("features") or []), agg=args.get("agg") or "sum",
                      top_n=args.get("top_n"), horizon=args.get("horizon"))  # fmt: skip

    def _check(self, method: str, intent: Intent) -> tuple[bool, str, int | None]:
        groups = int(self.frame[intent.group].nunique()) if intent.group else None
        ok, reason = check_method(method, intent, self.meta, len(self.frame), groups)
        return ok, reason, groups

    # --- tools ------------------------------------------------------------------------------
    def tool_method_guide(self, method: str | None = None) -> dict[str, Any]:
        return {"ok": True, "guide": method_guide(method)}

    def tool_past_analyses(self) -> dict[str, Any]:
        return {"ok": True, "past": self.history}

    def tool_validate_method(self, method: str, **args: Any) -> dict[str, Any]:
        intent = self._intent(method, args)
        ok, reason, groups = self._check(method, intent)
        self.steps.append(f"Checked {method.replace('_', ' ')}: {'fits' if ok else 'does not fit'}")
        return {"ok": True, "fits": ok, "reason": None if ok else f"{method} {reason}",
                "rows": len(self.frame), "group_count": groups}  # fmt: skip

    def tool_run_method(self, method: str, **args: Any) -> dict[str, Any]:
        intent = self._intent(method, args)
        ok, reason, _groups = self._check(method, intent)
        if not ok:
            return {"ok": False, "error": f"{method} {reason}. Choose another method."}
        params = method_params(method, intent, self.meta)
        used = [
            c
            for c in [intent.target, intent.group, intent.date, intent.text, *intent.features]
            if c
        ]
        data, cleaning = clean_for_analysis(self.frame, list(dict.fromkeys(used)))
        self.cleaning.extend(cleaning)
        result = METHODS[method](data, params)
        self.runs.append(
            {
                "method": method,
                "params": params,
                "result": result,
                "target": intent.target or intent.text,
            }
        )
        self.evidence += [result["metrics"], result["findings"]]
        table_ids = [self._add_table(t) for t in result["tables"]]
        chart_ids = [self._add_chart(c) for c in result["charts"]]
        self.steps.append(f"Ran {method.replace('_', ' ')}")
        return {"ok": True, "method": result.get("method", method), "findings": result["findings"],
                "metrics": result["metrics"], "assumptions": result["assumptions"], "warnings": result["warnings"],
                "tables": [self._preview(t) for t in table_ids],
                "charts": [{"id": c, "title": self.charts[c]["title"]} for c in chart_ids]}  # fmt: skip

    def tool_run_sql(self, sql: str, title: str = "Query result") -> dict[str, Any]:
        if self._sql is None:
            self._sql = SqlTool(self.safe_frame)
        result = self._sql.run(sql)
        if not result["ok"]:
            return result
        self.code.append(f"-- {title}\n{sql.strip()}")
        self.steps.append(f"Queried: {title}")
        frame = pd.DataFrame(result["rows"], columns=result["columns"])
        table_id = self._add_table(make_table(title[:120], frame, note=result.get("note")))
        return {"ok": True, "table": self._preview(table_id)}

    def tool_run_python(self, code: str, title: str = "Python result") -> dict[str, Any]:
        timeout, memory = self.sandbox
        output = run_python(code, self.safe_frame, timeout=timeout, memory_mb=memory)
        if not output.get("ok"):
            return {
                "ok": False,
                "error": output.get("error"),
                "stdout": output.get("stdout", "")[:1000],
            }
        self.code.append(f"# {title}\n{code.strip()}")
        self.steps.append(f"Computed: {title}")
        value = output.get("result")
        frame = result_frame(value)
        if frame is not None:
            table_id = self._add_table(make_table(title[:120], frame))
            return {
                "ok": True,
                "table": self._preview(table_id),
                "stdout": output.get("stdout", "")[:1000],
            }
        self.evidence.append(value)
        return {"ok": True, "result": value, "stdout": output.get("stdout", "")[:1000]}

    def tool_make_chart(
        self, table_id: str, chart_type: str, x: str, y: list[str], title: str
    ) -> dict[str, Any]:
        table = self.tables.get(table_id)
        if table is None:
            return {"ok": False, "error": f"No table {table_id}."}
        missing = [c for c in [x, *y] if c not in table["columns"]]
        if missing or not y or chart_type not in CHART_TYPES:
            return {
                "ok": False,
                "error": (
                    f"Columns not in {table_id}: {missing}" if missing else "Bad chart request."
                ),
            }
        frame = pd.DataFrame(table["rows"], columns=table["columns"])
        if chart_type == "scatter":
            points = frame[[x, y[0]]].dropna().values.tolist()
            chart = echarts.scatter(title[:120], points, x, y[0])
        else:
            build = echarts.bar if chart_type == "bar" else echarts.line
            chart = build(title[:120], frame[x].tolist(), {c: frame[c].tolist() for c in y}, x_name=x,
                          y_name=y[0] if len(y) == 1 else None)  # fmt: skip
        chart_id = self._add_chart(chart)
        self.steps.append(f"Charted: {title}")
        return {"ok": True, "chart": {"id": chart_id, "title": chart["title"]}}
