from __future__ import annotations

import random

import pytest

from modules.flashcards import engine
from modules.flashcards.domain import Card


def cards(n: int, wrong: set[int] = frozenset()) -> list[Card]:
    return [Card(i, f"w{i}", f"d{i}", 0, 1 if i in wrong else 0) for i in range(1, n + 1)]


@pytest.mark.parametrize("seed", range(40))
def test_back_loaded_keeps_late_items_out_of_the_first_half(seed):
    items = list(range(10))
    late = {3, 7}
    out = engine.back_loaded(items, late, random.Random(seed))
    assert sorted(out) == items
    assert not late & set(out[:5])


def test_back_loaded_all_late_is_a_plain_shuffle():
    assert sorted(engine.back_loaded([1, 2, 3], {1, 2, 3}, random.Random(1))) == [1, 2, 3]


@pytest.mark.parametrize("seed", range(30))
def test_test_mode_never_opens_with_a_word_missed_before(seed):
    deck = cards(8, wrong={1, 2})
    state = engine.start_test(1, deck, random.Random(seed))
    first_half = [qn["card"] for qn in state["questions"][:4]]
    assert not {1, 2} & set(first_half)


@pytest.mark.parametrize("seed", range(30))
def test_a_word_missed_on_options_does_not_open_the_written_stage(seed):
    rng = random.Random(seed)
    deck = cards(6)
    by_id = {c.id: c for c in deck}
    s = engine.start_learn(1, deck, "deep", rng)
    missed = s["current"]["card"]
    wrong = next(i for i, o in enumerate(s["current"]["options"]) if o != by_id[missed].definition)
    s, _ = engine.learn_choice(s, wrong, by_id, rng)
    s = engine.learn_skip(s, by_id, rng)
    while s["stage_i"] == 0:
        cur = s["current"]
        s, ok = engine.learn_choice(s, cur["answer"], by_id, rng)
        assert ok
    assert s["current"]["kind"] == "input"
    assert missed not in s["queue"][: len(s["queue"]) // 2]


def test_override_takes_the_word_back_off_the_slipped_list():
    rng = random.Random(3)
    deck = cards(4)
    by_id = {c.id: c for c in deck}
    s = engine.start_learn(1, deck, "reviewin", rng)
    card = s["current"]["card"]
    s, ok = engine.learn_typed(s, "щось не те", by_id, rng)
    assert not ok and card in s["slipped"]
    s = engine.learn_override(s, by_id, rng)
    assert card not in s["slipped"]


@pytest.mark.parametrize("seed", range(20))
def test_study_mismatch_comes_back_in_the_second_half(seed):
    rng = random.Random(seed)
    deck = cards(12)
    by_id = {c.id: c for c in deck}
    s = engine.start_study(1, deck, rng)
    words = s["round"]["words"]
    right = s["round"]["right"]
    for i, cid in enumerate(words):
        wrong_idx = next(j for j, r in enumerate(right) if r != cid)
        s = engine.study_pick(s, "w", i, s["rn"])
        s = engine.study_pick(s, "r", wrong_idx, s["rn"])
    queue_before = len(s["queue"])
    s, results = engine.study_check(s, by_id, rng)
    missed = [cid for cid, ok in results if not ok]
    full = s["round"]["words"] + s["queue"]
    for cid in missed:
        assert full.index(cid) >= (queue_before + len(missed)) // 2 - 1


def test_merge_carry_is_the_arithmetic_mean():
    assert engine.merge_carry([{"learn": 10, "test": 80, "match": 100}, {"learn": 50, "test": 0, "match": 0}]) == {
        "test": 0.4,
        "match": 0.5,
    }
    assert engine.merge_carry([{"learn": 10, "test": 0, "match": 0}] * 2) == {}
    assert engine.completion_parts(1, 2, {"match": 0.5})["match"] == 50
