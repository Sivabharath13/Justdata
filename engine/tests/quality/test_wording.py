"""AI wording: accepted only when grounded; every failure keeps the rules wording."""

import json
from typing import Any
from unittest.mock import patch

import pytest

from app.llm.client import LLMError, OpenAICompatibleClient
from app.quality.recommend import Option, Recommendation
from app.quality.wording import reword


class Scripted:
    def __init__(self, reply: dict[str, Any] | Exception) -> None:
        self.reply = reply
        self.sent: list[list[dict[str, Any]]] = []
        self.tools: list[list[dict[str, Any]]] = []

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        self.sent.append(messages)
        self.tools.append(tools)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def _recs() -> list[Recommendation]:
    evidence = {"count": 142, "pct": 14.2, "rows": 1000, "estimated": False}
    return [
        Recommendation("missing:age", "missing", "age", "low", evidence,
                       [Option("fill_median", "Fill with the median", "fill_missing", {"strategy": "median"})],
                       "fill_median", "Missing values in age", "age is empty in 142 of 1,000 rows (14.2%)."),
        Recommendation("pii:email", "pii", "email", "low", {"count": 0, "pct": 0.0, "rows": 1000,
                       "estimated": False}, [], None, "email looks like personal data", "Kept out of prompts."),
    ]  # fmt: skip


def _reply(items: list[dict[str, Any]], fenced: bool = False) -> dict[str, Any]:
    text = json.dumps({"items": items})
    return {"role": "assistant", "content": f"```json\n{text}\n```" if fenced else text}


def test_grounded_wording_is_used_and_marked_ai() -> None:
    client = Scripted(_reply([{"id": 0, "title": "Some ages are blank",
                               "explanation": "142 rows (14.2%) have no age."}], fenced=True))  # fmt: skip
    recs = reword(client, _recs())
    assert recs[0].title == "Some ages are blank" and recs[0].worded_by == "ai"
    assert recs[0].options == _recs()[0].options and recs[0].evidence == _recs()[0].evidence
    assert recs[1] == _recs()[1]  # personal data keeps the rules text
    assert client.tools == [[]]


def test_prompt_has_no_personal_data_notes_or_row_values() -> None:
    client = Scripted(_reply([]))
    reword(client, _recs())
    prompt = client.sent[0][1]["content"]
    assert "email" not in prompt
    assert json.loads(prompt)["items"][0]["evidence"]["count"] == 142


@pytest.mark.parametrize(
    "item",
    [
        {"id": 0, "title": "Ages", "explanation": "About 150 rows have no age."},  # invented number
        {"id": 0, "title": "", "explanation": "No age."},  # empty
        {"id": 0, "title": "x" * 500, "explanation": "No age."},  # too long
        {"id": 0, "title": 5, "explanation": "No age."},  # not text
        {"id": 7, "title": "Ages", "explanation": "No age."},  # unknown id
    ],
)
def test_bad_items_keep_the_rules_wording(item: dict[str, Any]) -> None:
    recs = reword(Scripted(_reply([item])), _recs())
    assert recs[0] == _recs()[0]


@pytest.mark.parametrize(
    "reply",
    [
        LLMError("HTTP 429"),
        {"content": "not json"},
        {"content": '{"items": "nope"}'},
        {"content": None},
    ],
)
def test_llm_failures_fall_back_to_rules(reply: Any) -> None:
    assert reword(Scripted(reply), _recs()) == _recs()


def test_no_client_means_rules() -> None:
    assert reword(None, _recs()) == _recs()


def test_plain_calls_send_no_tool_fields() -> None:
    client = OpenAICompatibleClient("https://example.invalid/v1", "k", "m")
    response = json.dumps(
        {"choices": [{"message": {"role": "assistant", "content": "{}"}}]}
    ).encode()
    with patch("urllib.request.urlopen") as urlopen:
        urlopen.return_value.__enter__.return_value.read.return_value = response
        client.chat([{"role": "user", "content": "hi"}], [])
        body = json.loads(urlopen.call_args.args[0].data)
    assert "tools" not in body and "tool_choice" not in body
