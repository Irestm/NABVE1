from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from core.i18n import t
from modules.flashcards import engine, messages
from modules.flashcards.domain import PROBLEM_SET_ID, Card, FlashcardsError, State

ActionName = Literal[
    "flip", "next", "prev", "choose", "answer", "dont_know", "hint", "override", "continue", "pick", "check"
]
Side = Literal["word", "translation"]
Effect = Literal["correct", "wrong", "undo_wrong", "demote"]
Verdict = Literal["correct", "wrong", "accepted"]


@dataclass(frozen=True)
class Action:
    name: ActionName
    index: int | None = None
    side: Side | None = None
    text: str | None = None


@dataclass(frozen=True)
class PairResult:
    card_id: int
    correct: bool


@dataclass(frozen=True)
class Feedback:
    verdict: Verdict
    card_id: int | None = None
    also: tuple[str, ...] = ()
    pairs: tuple[PairResult, ...] = ()
    streak: int | None = None
    stage_passed: bool = False


@dataclass(frozen=True)
class Outcome:
    state: State
    feedback: Feedback | None = None
    effects: list[tuple[int, Effect]] = field(default_factory=list)


Handler = Callable[[State, Action, dict[int, Card], random.Random, float], Outcome]


def hints_allowed(state: State) -> bool:
    return state["set_id"] != PROBLEM_SET_ID and not state.get("problem_run")


def is_finished(state: State) -> bool:
    if state["mode"] == "cards":
        return False
    if state["mode"] == "test":
        return engine.test_finished(state)
    return bool(state["finished"])


def score(state: State) -> tuple[int, int]:
    if state["mode"] == "learn":
        return state["right"], state["right"] + state["wrong"]
    if state["mode"] == "test":
        return state["score"], len(state["questions"])
    if state["mode"] == "study":
        return state["total"] - len(state["misses"]), state["total"]
    pairs = len(state["tiles"]) // 2
    return pairs, pairs


def _refuse() -> FlashcardsError:
    return FlashcardsError(t(messages.WRONG_ACTION))


def _index(action: Action) -> int:
    if action.index is None:
        raise _refuse()
    return action.index


def _changed(before: State, after: State) -> State:
    if after is before:
        raise _refuse()
    return after


def _answered(state: State, card_id: int, correct: bool, also: list[str] | None = None) -> Outcome:
    return Outcome(
        state=state,
        feedback=Feedback(verdict="correct" if correct else "wrong", card_id=card_id, also=tuple(also or ())),
        effects=[(card_id, "correct" if correct else "wrong")],
    )


def _accepted(state: State, card_id: int) -> Outcome:
    return Outcome(
        state=state, feedback=Feedback(verdict="accepted", card_id=card_id), effects=[(card_id, "undo_wrong")]
    )


def _play_cards(state: State, action: Action, cards: dict[int, Card], rng: random.Random, now: float) -> Outcome:
    if action.name not in ("flip", "next", "prev"):
        raise _refuse()
    return Outcome(engine.flashcards_move(state, action.name))


def _play_learn(state: State, action: Action, cards: dict[int, Card], rng: random.Random, now: float) -> Outcome:
    if not state["current"]:
        raise _refuse()
    card_id: int = state["current"]["card"]
    if action.name == "choose":
        after, correct = engine.learn_choice(state, _index(action), cards, rng)
        return _answered(_changed(state, after), card_id, correct)
    if action.name == "answer":
        after, correct = engine.learn_typed(state, action.text or "", cards, rng)
        also = _changed(state, after).pop("also", None)
        return _answered(after, card_id, correct, also)
    if action.name == "dont_know":
        return _answered(_changed(state, engine.learn_dont_know(state, card_id, cards, rng)), card_id, False)
    if action.name == "hint" and hints_allowed(state):
        return Outcome(_changed(state, engine.learn_hint(state)))
    if action.name == "override":
        return _accepted(_changed(state, engine.learn_override(state, cards, rng)), card_id)
    if action.name == "continue":
        return Outcome(_changed(state, engine.learn_skip(state, cards, rng)))
    raise _refuse()


def _override_test(state: State) -> Outcome:
    after = engine.test_override(state)
    if after["score"] == state["score"]:
        raise _refuse()
    return _accepted(after, state["last"]["card"])


def _play_test(state: State, action: Action, cards: dict[int, Card], rng: random.Random, now: float) -> Outcome:
    if action.name == "override":
        return _override_test(state)
    if engine.test_finished(state):
        raise _refuse()
    question = state["questions"][state["idx"]]
    card = cards[question["card"]]
    if action.name == "choose" and question["kind"] == "choice" and 0 <= _index(action) < len(question["options"]):
        after = engine.test_answer(state, card, _index(action))
        return _answered(after, card.id, after["last"]["ok"])
    if action.name == "answer" and question["kind"] == "input":
        after = engine.test_answer(state, card, action.text or "")
        return _answered(after, card.id, after["last"]["ok"], after["last"]["also"])
    if action.name == "dont_know":
        return _answered(engine.test_dont_know(state, state["idx"]), card.id, False)
    if action.name == "hint" and hints_allowed(state):
        return Outcome(_changed(state, engine.test_hint(state)))
    raise _refuse()


def _check_study(state: State, cards: dict[int, Card], rng: random.Random) -> Outcome:
    after, results = engine.study_check(state, cards, rng)
    _changed(state, after)
    effects: list[tuple[int, Effect]] = []
    for card_id, correct in results:
        effects.append((card_id, "correct" if correct else "wrong"))
        if not correct and state.get("general"):
            effects.append((card_id, "demote"))
    return Outcome(
        state=after,
        feedback=Feedback(
            verdict="correct" if all(correct for _, correct in results) else "wrong",
            pairs=tuple(PairResult(card_id, correct) for card_id, correct in results),
        ),
        effects=effects,
    )


def _play_study(state: State, action: Action, cards: dict[int, Card], rng: random.Random, now: float) -> Outcome:
    if action.name == "pick" and action.side is not None:
        side = "w" if action.side == "word" else "r"
        return Outcome(_changed(state, engine.study_pick(state, side, _index(action), state["rn"])))
    if action.name == "check":
        return _check_study(state, cards, rng)
    if not state["current"]:
        raise _refuse()
    card_id: int = state["current"]["card"]
    if action.name == "answer":
        after, correct = engine.study_typed(state, action.text or "", cards)
        also = _changed(state, after).pop("also", None)
        return _answered(after, card_id, correct, also)
    if action.name == "dont_know":
        return _answered(_changed(state, engine.study_dont_know(state, card_id)), card_id, False)
    if action.name == "hint" and hints_allowed(state):
        return Outcome(_changed(state, engine.study_hint(state)))
    if action.name == "override":
        return _accepted(_changed(state, engine.study_override(state, cards)), card_id)
    if action.name == "continue":
        return Outcome(_changed(state, engine.study_skip(state, cards, rng)))
    raise _refuse()


def _play_match(state: State, action: Action, cards: dict[int, Card], rng: random.Random, now: float) -> Outcome:
    if action.name != "pick":
        raise _refuse()
    after = engine.match_pick(state, _index(action), now)
    if after == state:
        raise _refuse()
    if after["mistakes"] > state["mistakes"]:
        return Outcome(after, Feedback(verdict="wrong"))
    if len(after["done"]) > len(state["done"]):
        return Outcome(after, Feedback(verdict="correct", card_id=state["tiles"][state["selected"]]["pair"]))
    return Outcome(after)


HANDLERS: dict[str, Handler] = {
    "cards": _play_cards,
    "learn": _play_learn,
    "test": _play_test,
    "study": _play_study,
    "match": _play_match,
}


def play(state: State, action: Action, cards: dict[int, Card], rng: random.Random, now: float) -> Outcome:
    return HANDLERS[state["mode"]](state, action, cards, rng, now)
