from __future__ import annotations

import random

import pytest

from modules.flashcards import engine
from modules.flashcards.domain import Card
from modules.flashcards.text import judge_answer, normalize, parse_terms


def test_parse_terms_accepts_quizlet_export_and_common_separators():
    raw = "apple\tяблуко\ncar - машина\n\nhouse — будинок\ndog: собака\nбез роздільника\n - порожній термін"
    pairs, bad = parse_terms(raw)
    assert pairs == [("apple", "яблуко"), ("car", "машина"), ("house", "будинок"), ("dog", "собака")]
    assert bad == [6, 7]


def test_parse_keeps_dashes_inside_definition():
    pairs, _ = parse_terms("e-mail - електронна пошта - лист")
    assert pairs == [("e-mail", "електронна пошта - лист")]


@pytest.mark.parametrize(
    "expected, given, ok",
    [
        ("яблуко", "Яблуко!", True),
        ("the apple", "apple", True),
        ("машина / автомобіль; авто", "авто", True),
        ("автомобіль", "автомобиль", True),
        ("кіт", "кит", False),
        ("електронна пошта", "елктрона пошта", True),
        ("будинок", "", False),
        ("будинок", "квартира", False),
    ],
)
def test_check_answer(expected, given, ok):
    assert judge_answer(expected, given)[0] is ok


def test_normalize_drops_punctuation_and_case():
    assert normalize("  The  Big, Red   Apple! ") == "big red apple"


CARDS = [Card(i, f"t{i}", f"d{i}") for i in range(1, 8)]


def test_flashcards_wrap_and_flip():
    s = engine.start_flashcards(1, CARDS[:3], random.Random(1))
    s = engine.flashcards_move(s, "flip")
    assert s["flipped"] is True
    s = engine.flashcards_move(s, "prev")
    assert s["idx"] == 2 and s["flipped"] is False


def test_test_mode_choices_have_one_right_answer_and_typed_override():
    rng = random.Random(5)
    s = engine.start_test(1, CARDS, rng)
    by_id = {c.id: c for c in CARDS}
    kinds = {q["kind"] for q in s["questions"]}
    assert kinds <= {"choice", "input"}
    for q in s["questions"]:
        if q["kind"] == "choice":
            assert len(q["options"]) == 4 and q["options"][q["answer"]] == by_id[q["card"]].definition
    q = s["questions"][0]
    card = by_id[q["card"]]
    wrong = (q["answer"] + 1) % 4 if q["kind"] == "choice" else "щось не те"
    s = engine.test_answer(s, card, wrong)
    assert s["score"] == 0 and s["wrong"] == [card.id]
    s2 = engine.test_override(s)
    if q["kind"] == "input":
        assert s2["score"] == 1 and s2["wrong"] == []
    else:
        assert s2 == s


def test_small_set_falls_back_to_typed_questions():
    s = engine.start_test(1, CARDS[:2], random.Random(1))
    assert {q["kind"] for q in s["questions"]} == {"input"}
    s = engine.start_test(1, CARDS[:2], random.Random(1), extra_definitions=["x", "y", "z"])
    assert all("options" in q for q in s["questions"] if q["kind"] == "choice")


def test_match_pairs_and_penalty():
    s = engine.start_match(1, CARDS[:2], random.Random(2), now=100.0)
    tiles = s["tiles"]
    a = next(i for i, t in enumerate(tiles) if t["pair"] == 1)
    b = next(i for i, t in enumerate(tiles) if t["pair"] == 1 and i != a)
    c = next(i for i, t in enumerate(tiles) if t["pair"] == 2)
    s = engine.match_pick(s, a, 101)
    s = engine.match_pick(s, c, 102)
    assert s["mistakes"] == 1 and s["done"] == []
    s = engine.match_pick(s, a, 103)
    s = engine.match_pick(s, b, 104)
    assert sorted(s["done"]) == sorted([a, b])
    rest = [i for i in range(len(tiles)) if i not in s["done"]]
    s = engine.match_pick(s, rest[0], 105)
    s = engine.match_pick(s, rest[1], 110)
    assert s["finished"] == 110 and engine.match_seconds(s) == 11.0
    assert engine.match_pick(s, 99, 120) == s
