"""Thematic analysis: column choice, positive/negative focus, scraped-boilerplate removal."""

import pandas as pd
import pytest

from app.intent.focus import detect_tone, pick_focus, pick_text_column
from app.jobs.analyze import analyse
from app.methods.thematic import clean_texts, contrast_phrases, focus_mask
from app.repository import ColumnMeta
from tests.helpers import typed_with_meta

GOOD = [
    "The cabin crew were friendly and the seat was comfortable for the whole night.",
    "Friendly crew, comfortable seat and tasty food, a lovely flight overall.",
    "Great lounge and friendly cabin crew who looked after us really well.",
    "Comfortable seat, friendly staff, good food and the flight left early.",
]
BAD = [
    "The flight was cancelled and customer service never answered our calls.",
    "Delayed for hours, then cancelled, and customer service refused a refund.",
    "Lost luggage and customer service kept us waiting for hours on the phone.",
    "Cancelled at the gate with no help from customer service or the agents.",
]
FORM = "\n\nType Of TravellerSolo Leisure\nSeat TypeEconomy Class\nRouteLondon to Paris\nSeat Comfort\n12345\nRecommended{}"


def _review(i: int) -> tuple[str, str, int]:
    good = i % 3 == 0
    body = (GOOD if good else BAD)[i % 4]
    byline = f'"Headline {i}"\n\nPerson {i} (United Kingdom) {i % 27 + 1}th March 2024\n\n✅ Trip Verified | '
    return (
        byline + body + FORM.format("yes" if good else "no"),
        "yes" if good else "no",
        5 if good else 1,
    )


@pytest.fixture
def reviews() -> pd.DataFrame:
    rows = [_review(i) for i in range(45)]
    return pd.DataFrame({
        "name": [f"{i} reviews Person {i} (United Kingdom) {i % 27 + 1}th May 2022" for i in range(45)],
        "details_review": [r[0] for r in rows],
        "recommendation": [r[1] for r in rows],
        "seat_comfort": [str(r[2]) for r in rows],
    })  # fmt: skip


def _meta(name: str, semantic: str | None, dtype: str = "text", unique: int = 40) -> ColumnMeta:
    return ColumnMeta(name, name, dtype, semantic, unique, 0.0)


def test_tone_detection() -> None:
    assert detect_tone("why do customers give positive feedback?") == "positive"
    assert detect_tone("what do people complain about?") == "negative"
    assert detect_tone("what themes appear in the comments?") is None
    assert detect_tone("good and bad points") is None


def test_text_column_prefers_review_like_names_over_first_free_text() -> None:
    columns = [_meta("name", "free_text"), _meta("details_review", "free_text")]
    assert pick_text_column([], columns) == "details_review"
    assert pick_text_column(["name"], columns) == "name"
    assert pick_text_column([], [_meta("notes_x", "category")]) is None


def test_focus_uses_yes_no_outcome_then_rating() -> None:
    outcome = _meta("recommendation", "category", "bool", 2)
    rating = _meta("overall_rating", None, "int", 5)
    assert pick_focus([rating, outcome], "positive") == {
        "column": "recommendation",
        "kind": "binary",
        "tone": "positive",
    }
    assert pick_focus([rating], "negative") == {
        "column": "overall_rating",
        "kind": "rating",
        "tone": "negative",
    }
    assert pick_focus([outcome], None) is None


def test_focus_mask_binary_and_rating() -> None:
    frame = pd.DataFrame({"rec": ["yes", "no", None, "Yes"], "stars": [5, 1, 3, 4]})
    positive, _ = focus_mask(frame, {"column": "rec", "kind": "binary", "tone": "positive"})
    negative, _ = focus_mask(frame, {"column": "rec", "kind": "binary", "tone": "negative"})
    assert positive.tolist() == [True, False, False, True]
    assert negative.tolist() == [False, True, False, False]  # missing is neither
    high, label = focus_mask(frame, {"column": "stars", "kind": "rating", "tone": "positive"})
    assert high.tolist() == [True, False, False, True] and label == "stars of 4 or more"


def test_clean_texts_strips_bylines_dates_and_form_lines(reviews: pd.DataFrame) -> None:
    cleaned = " ".join(clean_texts(reviews["details_review"])).lower()
    for leaked in ("recommendedyes", "recommendedno", "united kingdom", "march", "verified",
                   "12345", "seat typeeconomy", "routelondon"):  # fmt: skip
        assert leaked not in cleaned
    assert "friendly" in cleaned and "customer service" in cleaned


def test_contrast_phrases_prefers_the_specific_phrase() -> None:
    focus = pd.Series(BAD * 5)
    others = pd.Series(GOOD * 5)
    phrases = contrast_phrases(focus, others)
    assert phrases.iloc[0]["others_pct"] == 0
    assert "customer service" in phrases["phrase"].tolist()
    assert "customer" not in phrases["phrase"].tolist()


def test_positive_feedback_question_end_to_end(reviews: pd.DataFrame) -> None:
    typed, meta = typed_with_meta(reviews)
    out = analyse(typed, meta, "What are the most common reasons customers give positive feedback?",
                  lambda _p, _m: None)  # fmt: skip
    params = out["plan"]["params"]
    assert out["plan"]["chosen_method"] == "thematic_analysis"
    assert params["text"] == "details_review"
    assert params["focus"]["column"] == "recommendation"
    summary = out["report"]["summary"]
    assert summary.startswith("Positive responses (15 of 45")
    assert "friendly" in summary or "comfortable" in summary
    titles = [t["title"] for t in out["result"]["tables"]]
    assert titles[0] == "Phrases that set positive responses apart"
    assert "Average scores: positive responses vs the rest" in titles
    assert out["report"]["grounding_passed"] is True
