from __future__ import annotations

import random

from modules.flashcards import engine
from modules.flashcards.domain import Card

WORDS = [Card(i, f"word{i}", f"переклад{i}") for i in range(1, 24)]


BY_ID = {c.id: c for c in WORDS}


def _right(s, rng):
    cur = s["current"]
    if cur["kind"] == "choice":
        return engine.learn_choice(s, cur["answer"], BY_ID, rng)
    return engine.learn_typed(s, engine.learn_expected(s, BY_ID[cur["card"]]), BY_ID, rng)


def test_deep_has_two_tasks_per_word_in_portions_of_ten():
    rng = random.Random(1)
    s = engine.start_learn(1, WORDS, "deep", rng)
    assert [len(p) for p in s["portions"]] == [10, 10, 3]
    tasks, seen_stages = 0, []
    while not s["finished"]:
        seen_stages.append((s["p"], s["current"]["kind"]))
        s, ok = _right(s, rng)
        assert ok
        tasks += 1
    assert tasks == 2 * len(WORDS)
    for p in range(3):
        kinds = [k for pp, k in seen_stages if pp == p]
        assert kinds == ["choice"] * kinds.count("choice") + ["input"] * kinds.count("input")


def test_choice_has_four_options_one_right():
    s = engine.start_learn(1, WORDS, "deep", random.Random(2))
    cur = s["current"]
    assert len(cur["options"]) == 4 and len(set(cur["options"])) == 4
    assert cur["options"][cur["answer"]] == BY_ID[cur["card"]].definition


def test_wrong_choice_returns_word_to_end_and_blocks_next_portion():
    rng = random.Random(3)
    s = engine.start_learn(1, WORDS, "review", rng)
    first = s["current"]["card"]
    s, ok = engine.learn_choice(s, (s["current"]["answer"] + 1) % 4, BY_ID, rng)
    assert not ok and s["current"]["card"] == first
    assert s["pending"]["expected"] == f"переклад{first}" and s["pending"]["disputable"] is False
    s = engine.learn_skip(s, BY_ID, rng)
    assert s["queue"][-1] == first and s["queue"].count(first) == 1
    while s["queue"] != [first]:
        s, _ = _right(s, rng)
    assert s["p"] == 0
    s, _ = _right(s, rng)
    assert s["p"] == 1


def test_fire_every_ten_in_a_row_and_reset_on_mistake():
    rng = random.Random(4)
    s = engine.start_learn(1, WORDS, "review", rng)
    fires = []
    for i in range(1, 21):
        s, _ = _right(s, rng)
        if s["fire"]:
            fires.append(i)
    assert fires == [10, 20]
    s, _ = engine.learn_choice(s, (s["current"]["answer"] + 1) % 4, BY_ID, rng)
    assert s["streak"] == 0 and not s["fire"]


def test_typed_wrong_waits_then_override_or_skip():
    rng = random.Random(5)
    words = WORDS[:2]
    by_id = {c.id: c for c in words}
    s = engine.start_learn(1, words, "deep", rng, extra_definitions=["x", "y"])
    while s["current"]["kind"] == "choice":
        s, _ = engine.learn_choice(s, s["current"]["answer"], by_id, rng)
    card = s["current"]["card"]
    streak = s["streak"]
    s, ok = engine.learn_typed(s, "зовсім не те", by_id, rng)
    assert not ok and s["pending"]["given"] == "зовсім не те" and s["current"]["card"] == card
    assert engine.learn_typed(s, "ще раз", by_id, rng)[0] is s
    over = engine.learn_override(s, by_id, rng)
    assert over["pending"] is None and over["streak"] == streak + 1 and card not in over["queue"]
    assert over["wrong"] == s["wrong"] - 1 and over["right"] == s["right"] + 1
    skip = engine.learn_skip(s, by_id, rng)
    assert skip["pending"] is None and skip["queue"][-1] == card


def test_typed_direction_is_random_and_checked_against_the_right_side():
    rng = random.Random(6)
    dirs = set()
    for seed in range(20):
        s = engine.start_learn(1, WORDS[:1], "deep", random.Random(seed))
        dirs.add(s["current"]["dir"])
        card = WORDS[0]
        expected = card.definition if s["current"]["dir"] == "t2d" else card.term
        assert engine.learn_expected(s, card) == expected
    assert dirs == {"t2d", "d2t"}


def test_review_uses_practised_words_and_falls_back_to_all():
    seen = [Card(1, "a", "1", times_correct=1), Card(2, "b", "2"), Card(3, "c", "3", times_wrong=2)]
    s = engine.start_learn(1, seen, "review", random.Random(7))
    assert sorted(s["portions"][0]) == [1, 3] and s["stages"] == ["choice"]
    fresh = [Card(1, "a", "1"), Card(2, "b", "2")]
    assert sorted(engine.start_learn(1, fresh, "review", random.Random(7))["portions"][0]) == [1, 2]


def test_review_impossible_with_a_single_translation():
    s = engine.start_learn(1, [Card(1, "a", "1")], "review", random.Random(8))
    assert s["finished"] and s["stages"] == []


def test_out_of_turn_answers_change_nothing():
    rng = random.Random(9)
    s = engine.start_learn(1, WORDS[:3], "deep", rng)
    assert engine.learn_choice(s, 99, BY_ID, rng)[0] is s
    assert engine.learn_typed(s, "x", BY_ID, rng)[0] is s
    assert engine.learn_override(s, BY_ID, rng) is s and engine.learn_skip(s, BY_ID, rng) is s


def test_right_answer_position_varies_and_is_not_stuck_on_first_button():
    positions = []
    for seed in range(200):
        s = engine.start_learn(1, WORDS, "review", random.Random(seed))
        positions.append(s["current"]["answer"])
    counts = [positions.count(i) for i in range(4)]
    assert all(25 <= c <= 75 for c in counts), counts


def test_requeued_word_gets_fresh_options_and_position():
    changed = 0
    for seed in range(30):
        rng = random.Random(seed)
        s = engine.start_learn(1, WORDS, "review", rng)
        card, first = s["current"]["card"], s["current"]["options"]
        s, _ = engine.learn_choice(s, (s["current"]["answer"] + 1) % 4, BY_ID, rng)
        s = engine.learn_skip(s, BY_ID, rng)
        while s["current"]["card"] != card:
            s, _ = _right(s, rng)
        again = s["current"]["options"]
        assert BY_ID[card].definition in again
        changed += again != first
    assert changed >= 28


def test_dont_know_counts_wrong_and_requeues_the_word():
    rng = random.Random(10)
    s = engine.start_learn(1, WORDS, "review", rng)
    card = s["current"]["card"]
    new = engine.learn_dont_know(s, card, BY_ID, rng)
    assert new["wrong"] == 1 and new["streak"] == 0
    assert new["pending"] == {"given": engine.DONT_KNOW, "streak": 0, "disputable": False}
    assert engine.learn_dont_know(new, card, BY_ID, rng) is new
    assert engine.learn_override(new, BY_ID, rng) is new
    nxt = engine.learn_skip(new, BY_ID, rng)
    assert nxt["queue"][-1] == card and nxt["current"]["card"] != card and nxt["wrong"] == 1
