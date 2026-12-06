"""Optional AI wording for recommendations. The LLM rewrites titles and explanations only.

It sees issue types, column names and code-computed counts - never row values. Actions, options and
evidence always come from the rules. Every number in the new text must be in the evidence
(grounding_check); anything that fails keeps the rules wording.
"""

import json
import logging
from dataclasses import replace
from typing import Any

from app.llm.brief import mask
from app.llm.client import ChatClient, LLMError
from app.quality.recommend import Recommendation
from app.report.narrative import grounding_check

log = logging.getLogger(__name__)
MAX_TITLE = 120
MAX_EXPLANATION = 600
SYSTEM = (
    "You rewrite data quality notes for people who are not statisticians. Keep each note short, "
    "plain and calm. Use only the numbers given; never add new numbers, causes or actions. "
    'Reply with JSON only: {"items": [{"id": <id>, "title": "...", "explanation": "..."}]}. '
    f"Title at most {MAX_TITLE} characters, explanation at most {MAX_EXPLANATION}."
)


def _eligible(rec: Recommendation) -> bool:
    """Personal-data notes and names that masking would change keep the rules text."""
    return rec.issue_type != "pii" and (rec.column is None or mask(rec.column) == rec.column)


def _prompt_items(recs: list[Recommendation]) -> list[dict[str, Any]]:
    return [
        {"id": index, "issue": rec.issue_type, "column": rec.column, "evidence": rec.evidence,
         "options": [option.label for option in rec.options],
         "draft_title": rec.title, "draft_explanation": rec.explanation}  # fmt: skip
        for index, rec in enumerate(recs)
        if _eligible(rec)
    ]


def _parse(content: Any) -> list[dict[str, Any]]:
    text = str(content or "").strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    items = json.loads(text).get("items")
    if not isinstance(items, list):
        raise ValueError("no items")
    return [item for item in items if isinstance(item, dict)]


def _accepted(rec: Recommendation, item: dict[str, Any]) -> Recommendation | None:
    title, explanation = item.get("title"), item.get("explanation")
    if not isinstance(title, str) or not isinstance(explanation, str):
        return None
    title, explanation = title.strip(), explanation.strip()
    if not title or not explanation or len(title) > MAX_TITLE or len(explanation) > MAX_EXPLANATION:
        return None
    evidence = [rec.evidence, rec.title, rec.explanation, rec.column or ""]
    _, grounded = grounding_check([title, explanation], evidence)
    if not grounded:
        return None
    return replace(rec, title=title, explanation=explanation, worded_by="ai")


def reword(client: ChatClient | None, recs: list[Recommendation]) -> list[Recommendation]:
    """One LLM call for all recommendations; per-item fallback to the rules wording."""
    items = _prompt_items(recs)
    if client is None or not items:
        return recs
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps({"items": items}, ensure_ascii=False)},
    ]
    try:
        reply = _parse(client.chat(messages, []).get("content"))
    except LLMError as error:
        log.warning("recommendation wording: LLM unavailable (%s); using rules wording", error)
        return recs
    except (ValueError, AttributeError, TypeError) as error:
        log.warning(
            "recommendation wording unusable (%s); using rules wording", type(error).__name__
        )
        return recs
    by_id = {item.get("id"): item for item in reply}
    result = list(recs)
    for index, rec in enumerate(recs):
        item = by_id.get(index)
        accepted = _accepted(rec, item) if item and _eligible(rec) else None
        result[index] = accepted or rec
    return result
