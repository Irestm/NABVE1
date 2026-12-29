from __future__ import annotations

import random

import pytest

from modules.flashcards import engine
from modules.flashcards.domain import Card
from modules.flashcards.text import parse_lang, parse_set_blocks

WORDS = [("apple", "яблуко"), ("pear", "груша"), ("plum", "слива"), ("cherry", "вишня"), ("lemon", "лимон")]


def _cards(n: int = 5) -> list[Card]:
    return [Card(i, t, d) for i, (t, d) in enumerate(WORDS[:n], start=1)]


def _pair_all(state: dict, cards: dict[int, Card], wrong: set[int] = frozenset()) -> dict:
    rnd = state["round"]
    by_def = {cards[cid].definition: i for i, cid in enumerate(rnd["right"])}
    target = {i: by_def[cards[cid].definition] for i, cid in enumerate(rnd["words"])}
    swapped = [i for i, cid in enumerate(rnd["words"]) if cid in wrong]
    assert len(swapped) != 1, "one wrong word alone can't happen when every translation is used"
    for k, i in enumerate(swapped):
        target[i] = by_def[cards[rnd["words"][swapped[(k + 1) % len(swapped)]]].definition]
    for i in range(len(rnd["words"])):
        tr = target[i]
        state = engine.study_pick(state, "w", i, state["rn"])
        state = engine.study_pick(state, "r", tr, state["rn"])
    return state


def test_rounds_are_four_words_and_a_short_round_is_topped_up():
    cards = _cards()
    by_id = {c.id: c for c in cards}
    s = engine.start_study(1, cards, random.Random(3))
    assert len(s["round"]["words"]) == 4 and sorted(s["round"]["right"]) == sorted(s["round"]["words"])
    s, results = engine.study_check(_pair_all(s, by_id), by_id, random.Random(3))
    assert all(ok for _, ok in results) and s["matched"] == 4
    assert len(s["round"]["words"]) == 1 and len(s["round"]["right"]) == 4


def test_pick_makes_one_pair_per_translation_and_ignores_stale_rounds():
    s = engine.start_study(1, _cards(), random.Random(1))
    rn = s["rn"]
    assert engine.study_pick(s, "w", 0, rn + 1) is s
    assert engine.study_pick(s, "w", 9, rn) is s
    s = engine.study_pick(engine.study_pick(s, "w", 0, rn), "r", 2, rn)
    s = engine.study_pick(engine.study_pick(s, "r", 2, rn), "w", 1, rn)
    assert s["round"]["pairs"] == {"1": 2} and not engine.study_ready(s)


def test_wrong_word_comes_back_and_two_misses_send_it_to_writing():
    cards = _cards(4)
    by_id = {c.id: c for c in cards}
    rng = random.Random(5)
    s = engine.start_study(1, cards, rng)
    s, _ = engine.study_check(_pair_all(s, by_id, wrong={1, 2}), by_id, rng)
    assert s["misses"] == {"1": 1, "2": 1} and sorted(s["round"]["words"]) == [1, 2]
    s, _ = engine.study_check(_pair_all(s, by_id, wrong={1, 2}), by_id, rng)
    s, _ = engine.study_check(_pair_all(s, by_id), by_id, rng)
    assert s["phase"] == "write" and s["matched"] == 4
    assert sorted(map(tuple, s["tasks"])) == [(1, "d2t"), (1, "t2d"), (2, "d2t"), (2, "t2d")]
    assert all(a[0] != b[0] for a, b in zip(s["tasks"], s["tasks"][1:]))


def test_one_miss_is_not_enough_for_writing():
    cards = _cards(4)
    by_id = {c.id: c for c in cards}
    rng = random.Random(2)
    s = engine.start_study(1, cards, rng)
    s, _ = engine.study_check(_pair_all(s, by_id, wrong={1, 2}), by_id, rng)
    s, _ = engine.study_check(_pair_all(s, by_id), by_id, rng)
    assert s["finished"] and s["phase"] == "done"


@pytest.mark.parametrize("seed", range(20))
def test_spread_never_puts_one_word_twice_in_a_row(seed):
    tasks = [[cid, d] for cid in (1, 2, 3) for d in ("t2d", "d2t")]
    out = engine.spread_tasks(tasks, random.Random(seed))
    assert sorted(map(tuple, out)) == sorted(map(tuple, tasks))
    assert all(a[0] != b[0] for a, b in zip(out, out[1:]))


def test_writing_wrong_answer_returns_later_and_override_counts():
    cards = _cards(4)
    by_id = {c.id: c for c in cards}
    s = {**engine.start_study(1, cards, random.Random(1)), "misses": {"1": 2, "2": 2}, "queue": []}
    s = engine._study_write(s, by_id, random.Random(1))
    first = list(s["tasks"][0])
    s, ok = engine.study_typed(s, "щось не те", by_id)
    assert not ok and s["pending"]["disputable"]
    s = engine.study_skip(s, by_id, random.Random(1))
    assert s["tasks"][0] != first and first in s["tasks"] and s["tasks"][1] != first
    s, ok = engine.study_typed(s, "zzz", by_id)
    s = engine.study_override(s, by_id)
    assert s["right"] == 1 and s["wrong"] == 1 and len(s["tasks"]) == 3


@pytest.mark.parametrize(
    "raw, code",
    [
        ("словацька (sk)", "sk"),
        ("Slovak", "sk"),
        ("sk", "sk"),
        ("англійська (en)", "en"),
        ("чеська", "cs"),
        ("клінгонська", None),
    ],
)
def test_parse_lang(raw, code):
    assert parse_lang(raw) == code


def test_blocks_carry_their_language():
    blocks = parse_set_blocks("```\nНАБІР: Їжа\nМОВА: словацька (sk)\njablko - яблуко\n```\nНАБІР: Food\nbread - хліб")
    assert [(t, p, lang) for t, p, _, lang in blocks] == [
        ("Їжа", [("jablko", "яблуко")], "sk"),
        ("Food", [("bread", "хліб")], None),
    ]
