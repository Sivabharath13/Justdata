"""LLM brain with a scripted client: tool loop, validation, grounding, safety, fallback."""

import json
from typing import Any

import numpy as np
import pandas as pd
import pytest

from app.config import Settings
from app.llm.agent import run_agent
from app.llm.brief import dataset_brief, mask
from app.llm.client import LLMError, client_from_settings, http_error_reason
from app.llm.sql_tool import SqlTool, check_sql
from app.llm.tools import Toolbox
from tests.helpers import typed_with_meta

RNG = np.random.default_rng(5)


@pytest.fixture
def sales() -> tuple[pd.DataFrame, list]:
    rows = 40
    frame = pd.DataFrame({
        "region": RNG.choice(["North", "South", "East"], rows),
        "revenue": RNG.uniform(10, 100, rows).round(2),
        "email": [f"user{i}@example.com" for i in range(rows)],
    }).astype(str)  # fmt: skip
    return typed_with_meta(frame)


def _call(name: str, args: dict[str, Any], call_id: str = "c1") -> dict[str, Any]:
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}  # fmt: skip


class Scripted:
    """Returns the queued assistant messages in order and records what it was sent."""

    def __init__(self, replies: list[dict[str, Any]]) -> None:
        self.replies = list(replies)
        self.sent: list[list[dict[str, Any]]] = []

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        self.sent.append(json.loads(json.dumps(messages, default=str)))
        if not self.replies:
            raise LLMError("script exhausted")
        return self.replies.pop(0)


def _tool_result(client: Scripted, index: int) -> dict[str, Any]:
    tool_messages = [m for m in client.sent[-1] if m["role"] == "tool"]
    return json.loads(tool_messages[index]["content"])


def test_agent_runs_sql_then_answers_with_grounded_numbers(sales) -> None:
    frame, meta = sales
    sql = "SELECT region, ROUND(SUM(revenue), 2) AS total FROM data GROUP BY region ORDER BY total DESC"
    client = Scripted([_call("run_sql", {"sql": sql, "title": "Revenue by region"}), None])
    expected = SqlTool(frame).run(sql)["rows"]
    top, total = expected[0]
    client.replies[1] = _call("final_answer", {
        "answer": f"{top} has the highest revenue at {total}.",
        "key_points": ["Revenue reached 999999 in one region."],  # invented: must be dropped
        "method": {"chosen": "sql aggregate", "why": "A total by region answers it.", "verdict": "suitable"},
        "show": ["T1"],
    }, "c2")  # fmt: skip

    output = run_agent(client, frame, meta, "Which region earns most?", lambda _p, _m: None)

    assert output["report"]["summary"] == f"{top} has the highest revenue at {total}."
    assert all("999999" not in s for s in output["report"]["body"])
    assert output["report"]["grounding_passed"] is False
    assert output["result"]["tables"][0]["title"] == "Revenue by region"
    assert "SELECT region" in output["result"]["code"]
    assert output["plan"]["chosen_method"] == "custom_analysis"


def test_agent_validates_then_runs_tested_method(sales) -> None:
    frame, meta = sales
    client = Scripted([
        _call("validate_method", {"method": "welch_t_test", "target": "revenue", "group": "region"}),
        _call("run_method", {"method": "group_comparison", "target": "revenue", "group": "region"}, "c2"),
        _call("final_answer", {"answer": "See the comparison.", "key_points": [],
                               "method": {"chosen": "group_comparison", "verdict": "caveats",
                                          "considered": ["welch_t_test", "anova", "kruskal_wallis"],
                                          "why": "Three regions, so a t-test does not fit."}}, "c3"),
    ])  # fmt: skip

    output = run_agent(client, frame, meta, "Is revenue different by region?", lambda _p, _m: None)

    validation = json.loads([m for m in client.sent[1] if m["role"] == "tool"][0]["content"])
    assert validation["fits"] is False and "exactly two groups" in validation["reason"]
    assert output["plan"]["chosen_method"] == "group_comparison"
    assert output["plan"]["verdict"] == "caveats"
    assert "Considered: welch_t_test" in output["plan"]["reason"]
    assert output["result"]["metrics"]
    assert output["charts"]


def test_profile_hides_pii_and_raw_rows(sales) -> None:
    frame, meta = sales
    brief = json.dumps(dataset_brief(frame, meta))
    assert "@example.com" not in brief
    toolbox = Toolbox(frame, meta, [])
    assert "email" not in toolbox.safe_frame.columns
    result = toolbox.call("run_sql", {"sql": "SELECT email FROM data", "title": "x"})
    assert result["ok"] is False


def test_bad_tool_calls_return_errors_not_crashes(sales) -> None:
    frame, meta = sales
    toolbox = Toolbox(frame, meta, [])
    assert toolbox.call("run_method", {"method": "anova", "target": "nope"})["ok"] is False
    assert toolbox.call("delete_everything", {})["ok"] is False
    assert toolbox.call("make_chart", {"table_id": "T9", "chart_type": "bar", "x": "a", "y": ["b"],
                                       "title": "t"})["ok"] is False  # fmt: skip


@pytest.mark.parametrize(
    "sql",
    ["DELETE FROM data", "SELECT 1; DROP TABLE data", "PRAGMA table_info(data)",
     "ATTACH DATABASE 'x' AS y", "update data set revenue = 0"],
)  # fmt: skip
def test_sql_guard_refuses_writes(sql: str) -> None:
    assert check_sql(sql) is not None


def test_agent_without_final_answer_raises(sales) -> None:
    frame, meta = sales
    client = Scripted([{"role": "assistant", "content": "I think North."}] * 3)
    with pytest.raises(LLMError):
        run_agent(client, frame, meta, "Which region?", lambda _p, _m: None, max_steps=3)


def test_client_needs_key_model_and_https() -> None:
    assert client_from_settings(Settings(llm_api_key="", llm_model="m")) is None
    assert client_from_settings(Settings(llm_api_key="k", llm_model="")) is None
    assert (
        client_from_settings(Settings(llm_api_key="k", llm_model="m", llm_base_url="http://x"))
        is None
    )
    assert (
        client_from_settings(Settings(llm_api_key="k", llm_model="m", llm_provider="gemini"))
        is not None
    )


def test_mask_hides_emails_and_long_numbers() -> None:
    assert mask("mail a.b@x.com or call 555 123 4567") == "mail [email] or call [number]"


def test_http_error_reason_is_readable_and_never_has_the_key() -> None:
    body = b'{"error": {"message": "google/x is no longer available for sk-or-secret"}}'
    reason = http_error_reason(404, body, "sk-or-secret")
    assert reason.startswith("HTTP 404, the model was not found; choose another model in Settings")
    assert "no longer available" in reason and "sk-or-secret" not in reason
    assert (
        http_error_reason(500, b"<html>oops</html>", "k")
        == "HTTP 500, the provider returned an error"
    )
    assert len(http_error_reason(401, b'{"error": {"message": "' + b"x" * 500 + b'"}}', "k")) < 160


def test_python_results_that_read_as_tables_become_tables() -> None:
    from app.llm.tools import result_frame

    counts = result_frame({"crew": 42, "seat": 30})
    assert counts is not None and counts.to_dict("list") == {
        "item": ["crew", "seat"],
        "value": [42, 30],
    }
    nested = result_frame(
        {"positive": {"crew": 42, "seat": 30}, "negative": {"crew": 9, "seat": 3}}
    )
    assert nested is not None and list(nested.columns) == ["item", "positive", "negative"]
    records = result_frame([{"a": 1, "b": "x"}, {"a": 2, "b": "y"}])
    assert records is not None and len(records) == 2
    assert result_frame({"type": "table", "columns": ["a"], "rows": [[1]]}) is not None
    assert result_frame(3.2) is None
    assert result_frame({"only": 1}) is None
    assert result_frame({"mixed": [1, 2], "x": 3}) is None
