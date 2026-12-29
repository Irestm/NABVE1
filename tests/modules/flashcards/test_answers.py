from __future__ import annotations

import random

import pytest

from modules.flashcards import engine
from modules.flashcards.domain import Card
from modules.flashcards.text import judge_answer


@pytest.mark.parametrize(
    "expected, given, ok, also",
    [
        ("машина / автомобіль", "машина", True, ["автомобіль"]),
        ("машина / автомобіль", "автомобиль", True, ["машина"]),
        ("машина / автомобіль", "машина/автомобіль", True, []),
        ("машина / автомобіль", "автомобіль / машина", True, []),
        ("машина / автомобіль; авто", "авто", True, ["машина", "автомобіль"]),
        ("машина / автомобіль", "машина/груша", False, []),
        ("машина / автомобіль", "груша", False, []),
        ("яблуко", "яблуко", True, []),
        ("яблуко", "яблуко/груша", False, []),
        ("яблуко", "", False, []),
    ],
)
def test_judge_answer(expected, given, ok, also):
    assert judge_answer(expected, given) == (ok, also)


def _miss_then_right(s, misses, cards, rng):
    for _ in range(misses):
        s, ok = engine.learn_typed(s, "груша", cards, rng)
        assert not ok
        s = engine.learn_skip(s, cards, rng)
    return engine.learn_typed(s, engine.learn_expected(s, cards[s["current"]["card"]]), cards, rng)[0]


@pytest.mark.parametrize("misses, problem", [(2, []), (3, [1])])
def test_more_than_two_typed_mistakes_make_a_problem_word(misses, problem):
    cards = {1: Card(1, "apple", "яблуко")}
    rng = random.Random(1)
    s = _miss_then_right(engine.start_learn(1, list(cards.values()), "deep", rng), misses, cards, rng)
    assert s["finished"] and engine.problem_words(s) == problem


def test_wrong_options_dont_count_and_override_takes_a_mistake_back():
    words = [Card(i, f"w{i}", f"t{i}") for i in range(1, 5)]
    cards = {c.id: c for c in words}
    rng = random.Random(2)
    s = engine.start_learn(1, words, "review", rng)
    for _ in range(4):
        cur = s["current"]
        s, _ = engine.learn_choice(s, (cur["answer"] + 1) % 4, cards, rng)
        s = engine.learn_skip(s, cards, rng)
    assert engine.problem_words(s) == []

    s = engine.start_learn(1, [Card(1, "apple", "яблуко")], "deep", rng)
    s, _ = engine.learn_typed(s, "груша", cards, rng)
    assert s["typed_wrong"] == {"1": 1}
    s = engine.learn_override(s, {1: Card(1, "apple", "яблуко")}, rng)
    assert s["typed_wrong"] == {"1": 0}


def test_dont_know_counts_only_while_writing():
    cards = {1: Card(1, "apple", "яблуко")}
    s = engine.start_learn(1, list(cards.values()), "deep", random.Random(3))
    s = engine.learn_dont_know(s, 1, cards, random.Random(3))
    assert s["typed_wrong"] == {"1": 1}


def test_problem_session_has_only_those_words_but_options_from_the_whole_set():
    words = [Card(i, f"w{i}", f"t{i}") for i in range(1, 9)]
    s = engine.start_learn(1, words, "deep", random.Random(4), only=[3, 5])
    assert s["words"] == 2 and sorted(s["portions"][0]) == [3, 5] and s["problem_run"]
    assert len(s["current"]["options"]) == 4


def test_completion_weighs_every_mode_the_same():
    assert engine.completion_percent(10, 10, {}) == 33
    assert engine.completion_percent(10, 10, {"test": 1.0, "match": 1.0}) == 100
    assert engine.completion_percent(5, 10, {"test": 0.8}) == 43
    assert engine.completion_percent(0, 0, {"test": 1.0}) == 0
    assert engine.completion_parts(10, 10, {"learn": 1.0}) == {"learn": 100, "test": 0, "match": 0}
