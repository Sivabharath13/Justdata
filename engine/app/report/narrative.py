"""Report from result JSON only, plus a grounding check: every number in the text must exist in the results."""

import math
import re
from typing import Any

NUMBER = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")
# Numbers that are wording, not results ("95% interval", "1-unit", "top 10", "2-D").
STRUCTURAL = {0.0, 1.0, 2.0, 3.0, 5.0, 10.0, 95.0, 100.0, 0.05, 0.001}

FOLLOW_UPS = {
    "describe": ["Is {target} different between {group} groups?", "What drives {target}?",
                 "Forecast {target} for the next 6 months"],
    "compare": ["What drives {target}?", "What is the total {target} by {group}?"],
    "relationship": ["Is {target} different between {group} groups?", "Group the rows into segments"],
    "forecast": ["What is the {target} trend by month?", "What drives {target}?"],
    "segment": ["What drives {target}?", "Give me an overview of this data"],
    "themes": ["Give me an overview of this data"],
}  # fmt: skip


def _collect_numbers(value: Any, into: set[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, int | float):
        if math.isfinite(value):
            into.add(float(value))
    elif isinstance(value, dict):
        for item in value.values():
            _collect_numbers(item, into)
    elif isinstance(value, list | tuple):
        for item in value:
            _collect_numbers(item, into)
    elif isinstance(value, str):
        for match in NUMBER.findall(value):
            into.add(float(match.replace(",", "")))


def _decimals(text: str) -> int:
    return len(text.split(".")[1]) if "." in text else 0


def _grounded(text: str, allowed: set[float]) -> bool:
    """True if the displayed number is some evidence value rounded the way it is shown.

    Also accepts the absolute value ("down 12%") and a percentage of a proportion (0.9 -> 90%).
    """
    number = abs(float(text.replace(",", "")))
    if number in STRUCTURAL:
        return True
    places = _decimals(text)
    for value in allowed:
        for candidate in (abs(value), abs(value) * 100):
            if round(candidate, places) == number or abs(candidate - number) <= max(
                number * 1e-9, 1e-12
            ):
                return True
            # Large numbers shown with fewer significant digits (1,234,567 -> 1,234,570).
            if number >= 1000 and abs(candidate - number) <= number * 0.0005:
                return True
    return False


def grounding_check(sentences: list[str], evidence: Any) -> tuple[list[str], bool]:
    """Drop any sentence with a number that is not in the evidence (with rounding tolerance)."""
    allowed: set[float] = set()
    _collect_numbers(evidence, allowed)
    kept = []
    for sentence in sentences:
        if all(_grounded(n, allowed) for n in NUMBER.findall(sentence)):
            kept.append(sentence)
    return kept, len(kept) == len(sentences)


def _follow_ups(goal: str, target: str | None, group: str | None) -> list[str]:
    suggestions = []
    for template in FOLLOW_UPS.get(goal, []):
        if ("{target}" in template and not target) or ("{group}" in template and not group):
            continue
        suggestions.append(template.format(target=target, group=group))
    return suggestions[:3]


def build_report(main: dict[str, Any], eda: dict[str, Any], plan: dict[str, Any],
                 question: str, extra_evidence: Any = None) -> dict[str, Any]:  # fmt: skip
    findings = list(main["findings"]) or list(eda["findings"])
    evidence = [main["tables"], main["metrics"], eda["tables"], eda["metrics"], question, extra_evidence,
                plan.get("params")]  # fmt: skip
    body, passed = grounding_check(findings, evidence)
    if not body:
        body = [
            "The analysis ran, but no statement could be confirmed from the numbers; see the tables."
        ]
    caveats = list(dict.fromkeys(
        [plan["reason"]] if plan["verdict"] in ("not_suitable", "caveats") else []
    ))  # fmt: skip
    caveats += [f"{a['check'].replace('_', ' ').capitalize()}: {a['detail']}" for a in main["assumptions"]
                if not a["passed"]]  # fmt: skip
    caveats += main["warnings"]
    params = plan.get("params") or {}
    target = params.get("target") or plan.get("target_column")
    group = params.get("group")
    if not group:
        features = params.get("features") or []
        group = features[0] if features else None
    return {
        "summary": body[0],
        "body": body,
        "caveats": list(dict.fromkeys(caveats)),
        "follow_ups": _follow_ups(plan["goal"], target, group),
        "grounding_passed": passed,
    }
