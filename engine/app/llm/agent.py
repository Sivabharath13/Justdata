"""The LLM brain: a senior-analyst agent that plans, calls tools and explains.

Flow: profile -> choose/validate method -> run (code computes) -> sanity-check -> chart ->
final_answer -> grounding check (every number in the text must come from a tool result).
Output has the same shape as the rule pipeline, so storage and the results page are shared.
"""

import json
import logging
from collections.abc import Callable
from typing import Any

import pandas as pd

from app.intent.parser import METHOD_GOAL
from app.llm.brief import dataset_brief
from app.llm.client import ChatClient, LLMError
from app.llm.prompt import FINISH_NOW, SYSTEM_PROMPT
from app.llm.tools import TOOL_SPECS, Toolbox
from app.report.narrative import grounding_check
from app.repository import ColumnMeta

log = logging.getLogger(__name__)
MAX_TOOL_RESULT_CHARS = 12000
MAX_CHARTS = 4
MAX_TEXT = 400
LABELS = {
    "method_guide": "Looking up methods", "past_analyses": "Reading past analyses",
    "validate_method": "Checking the method fits", "run_method": "Running the analysis",
    "run_sql": "Querying the data", "run_python": "Running analysis code", "make_chart": "Building a chart",
}  # fmt: skip


def _arguments(call: dict[str, Any]) -> dict[str, Any]:
    raw = call.get("function", {}).get("arguments") or "{}"
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _texts(value: Any, limit: int = 8) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip()[:MAX_TEXT] for item in value if str(item).strip()][:limit]


def _converse(client: ChatClient, toolbox: Toolbox, messages: list[dict[str, Any]], max_steps: int,
              report: Callable[[int, str], None]) -> dict[str, Any]:  # fmt: skip
    for step in range(max_steps):
        if step == max_steps - 2:
            messages.append({"role": "user", "content": FINISH_NOW})
        message = client.chat(messages, TOOL_SPECS)
        messages.append({**message, "role": "assistant"})
        calls = message.get("tool_calls") or []
        if not calls:
            messages.append({"role": "user", "content": "Use the tools, then call final_answer."})
            continue
        final = None
        for call in calls:
            name = call.get("function", {}).get("name", "")
            args = _arguments(call)
            if name == "final_answer":
                final, result = args, {"ok": True}
            else:
                report(min(90, 20 + 6 * step), LABELS.get(name, "Analysing"))
                result = toolbox.call(name, args)
            content = json.dumps(result, default=str)[:MAX_TOOL_RESULT_CHARS]
            messages.append(
                {"role": "tool", "tool_call_id": call.get("id", ""), "content": content}
            )
        if final is not None:
            return final
    raise LLMError("The LLM did not finish within the step limit")


def run_agent(client: ChatClient, frame: pd.DataFrame, columns: list[ColumnMeta], question: str,
              report: Callable[[int, str], None], history: list[dict[str, Any]] | None = None,
              max_steps: int = 12, sandbox: tuple[int, int] = (20, 1024)) -> dict[str, Any]:  # fmt: skip
    brief = dataset_brief(frame, columns)
    toolbox = Toolbox(frame, columns, history or [], *sandbox)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(
            {"question": question, "data_profile": brief, "past_analyses_available": len(history or [])},
            default=str)},
    ]  # fmt: skip
    report(15, "Reading the data profile")
    try:
        final = _converse(client, toolbox, messages, max_steps, report)
    finally:
        toolbox.close()
    report(92, "Checking every number")
    return assemble(final, toolbox, brief, question)


def _plan(final: dict[str, Any], toolbox: Toolbox) -> dict[str, Any]:
    choice = final.get("method") if isinstance(final.get("method"), dict) else {}
    main = toolbox.runs[-1] if toolbox.runs else None
    chosen = main["method"] if main else ("custom_analysis" if toolbox.code else "descriptive")
    verdict = (
        choice.get("verdict")
        if choice.get("verdict") in ("suitable", "caveats", "not_suitable")
        else "suitable"
    )
    considered = _texts(choice.get("considered"), 4)
    reason = str(choice.get("why") or "").strip()[:MAX_TEXT]
    if considered:
        reason += f" Considered: {', '.join(considered)}."
    return {
        "goal": METHOD_GOAL.get(chosen, "describe"), "chosen_method": chosen, "verdict": verdict,
        "reason": reason.strip() or "Chosen by the analyst model from the data profile.",
        "params": main["params"] if main else {}, "user_method": (str(choice.get("user_method") or "")[:60] or None),
        "target_column": main["target"] if main else None, "alternative": None,
        "steps": toolbox.steps or ["Answered from the data profile"],
    }  # fmt: skip


def _shown(
    final: dict[str, Any], toolbox: Toolbox
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    show = [s for s in _texts(final.get("show"), 20) if s in toolbox.tables or s in toolbox.charts]
    if not show:
        show = list(toolbox.tables) + list(toolbox.charts)
    tables = [toolbox.tables[s] for s in show if s in toolbox.tables]
    charts = [toolbox.charts[s] for s in show if s in toolbox.charts][:MAX_CHARTS]
    return tables, charts


def assemble(
    final: dict[str, Any], toolbox: Toolbox, brief: dict[str, Any], question: str
) -> dict[str, Any]:
    evidence = [toolbox.evidence, brief, question]
    main = toolbox.runs[-1]["result"] if toolbox.runs else None
    sentences = [
        str(final.get("answer") or "").strip()[:MAX_TEXT],
        *_texts(final.get("key_points")),
    ]
    body, body_ok = grounding_check([s for s in sentences if s], evidence)
    if not body:
        body = [
            "The analysis ran, but no statement could be confirmed from the numbers; see the tables."
        ]
    caveats = _texts(final.get("data_quality")) + [
        f"Assumption: {a}" for a in _texts(final.get("assumptions"))
    ]
    caveats += _texts(final.get("caveats"))
    if main:
        caveats += [f"{a['check'].replace('_', ' ').capitalize()}: {a['detail']}"
                    for a in main["assumptions"] if not a["passed"]] + list(main["warnings"])  # fmt: skip
    caveats, caveats_ok = grounding_check(list(dict.fromkeys(caveats)), evidence)
    plan = _plan(final, toolbox)
    tables, charts = _shown(final, toolbox)
    cleaning = list({(c["action"], c.get("column")): c for c in toolbox.cleaning}.values()) or [
        {"action": "load", "rows_affected": int(brief["rows"]),
         "detail": "Read-only queries on a working copy; the uploaded data stays unchanged."}]  # fmt: skip
    if not (body_ok and caveats_ok):
        log.info("grounding removed sentences with unverified numbers")
    return {
        "plan": plan,
        "cleaning": cleaning,
        "result": {
            "method": plan["chosen_method"], "tables": tables, "metrics": main["metrics"] if main else {},
            "assumptions": main["assumptions"] if main else [], "warnings": main["warnings"] if main else [],
            "findings": body, "code": "\n\n".join(toolbox.code),
        },
        "charts": charts,
        "report": {
            "summary": body[0], "body": body, "caveats": caveats,
            "follow_ups": [f[:150] for f in _texts(final.get("follow_ups"), 3)],
            "grounding_passed": body_ok and caveats_ok,
        },
    }  # fmt: skip
