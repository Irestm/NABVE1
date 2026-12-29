from __future__ import annotations

import random

from modules.flashcards import engine
from modules.flashcards.domain import Card

WORDS = [Card(i, f"word{i}", f"переклад{i}") for i in range(1, 24)]


BY_ID = {c.id: c for c in WORDS}


def _right(s, rng):
    cur = s["current"]
    if cur["kind"] == "choice":
        return engine.learn_choice(s, cur["answer"], BY_ID, rng)[0]
    return engine.learn_typed(s, engine.learn_expected(s, BY_ID[cur["card"]]), BY_ID, rng)[0]


def test_learn_percent_grows_monotonically_to_100():
    rng = random.Random(1)
    s = engine.start_learn(1, WORDS, "deep", rng)
    assert engine.learn_percent(s) == 0
    seen = []
    while not s["finished"]:
        s = _right(s, rng)
        seen.append(engine.learn_percent(s))
    assert seen == sorted(seen) and seen[-1] == 100 and max(seen[:-1]) <= 99
    assert seen[len(seen) // 2 - 1] == 50


def test_wrong_answer_does_not_advance_percent():
    rng = random.Random(2)
    s = engine.start_learn(1, WORDS, "review", rng)
    before = engine.learn_percent(s)
    s, _ = engine.learn_choice(s, (s["current"]["answer"] + 1) % 4, BY_ID, rng)
    assert engine.learn_percent(s) == before


def test_resume_skips_a_word_deleted_while_paused():
    rng = random.Random(3)
    s = engine.start_learn(1, WORDS, "review", rng)
    gone = s["current"]["card"]
    left = {k: v for k, v in BY_ID.items() if k != gone}
    r = engine.learn_resume(s, left, rng)
    assert r["current"]["card"] != gone and r["current"]["card"] in left
    same = engine.learn_resume(s, BY_ID, rng)
    assert same["current"] == s["current"]


def test_a_session_paused_before_the_update_resumes_and_plays():
    rng = random.Random(2)
    deck = [Card(i, f"w{i}", f"d{i}") for i in range(1, 5)]
    by_id = {c.id: c for c in deck}
    s = engine.start_learn(1, deck, "deep", rng)
    s.pop("slipped")
    s = engine.learn_resume(s, by_id, rng)
    wrong = next(i for i, o in enumerate(s["current"]["options"]) if o != by_id[s["current"]["card"]].definition)
    s, ok = engine.learn_choice(s, wrong, by_id, rng)
    assert not ok and s["slipped"] == [s["current"]["card"]]
