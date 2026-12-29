from __future__ import annotations

import random

import pytest

from modules.flashcards import engine, game, library
from modules.flashcards.domain import FlashcardsError, State
from modules.flashcards.game import GameMode, Turn
from modules.flashcards.play import Action
from modules.flashcards.views import game_model
from tests.modules.flashcards.conftest import TODAY, Player

MAX_STEPS = 1500
NAMES = ("flip", "next", "prev", "choose", "answer", "dont_know", "hint", "override", "continue", "pick", "check")


def _deck(rng: random.Random) -> str:
    size = rng.randint(2, 14)
    return "\n".join(f"word{i} - перевод{rng.randrange(size) if rng.random() < 0.2 else i}" for i in range(size))


def _any_action(rng: random.Random) -> Action:
    return Action(
        rng.choice(NAMES),
        rng.choice([None, -1, 0, 1, 99]),
        rng.choice([None, "word", "translation"]),
        rng.choice([None, "", "совсем не то"]),
    )


def _pair_action(state: State, rng: random.Random) -> Action:
    current = state["round"]
    if engine.study_ready(state):
        return Action("check")
    if current["sel"] is not None:
        side, index = current["sel"]
        if side == "r":
            return Action("pick", index, "translation")
        right = current["right"].index(current["words"][index])
        return Action("pick", right if rng.random() < 0.7 else rng.randrange(len(current["right"])), "translation")
    free = [index for index in range(len(current["words"])) if str(index) not in current["pairs"]]
    return Action("pick", rng.choice(free), "word")


def _question_action(turn: Turn, question: State, rng: random.Random) -> Action:
    right = rng.random() < 0.7
    if question.get("kind") == "choice":
        return Action("choose", question["answer"] if right else rng.randrange(len(question["options"])))
    card = turn.cards[question["card"]]
    expected = card.definition if question.get("dir", "t2d") == "t2d" else card.term
    return Action("answer", text=expected if right else "совсем не то")


def _likely_action(turn: Turn, rng: random.Random) -> Action:
    state = turn.state
    if state["mode"] == "match":
        return Action("pick", rng.randrange(len(state["tiles"])))
    if state["mode"] == "test":
        return _question_action(turn, state["questions"][state["idx"]], rng)
    if state["mode"] == "study" and state["phase"] == "match":
        return _pair_action(state, rng)
    if state["pending"]:
        return Action(rng.choice(["continue", "override"]))
    return _question_action(turn, state["current"], rng)


def _check_state(state: State) -> None:
    if state["mode"] == "learn":
        assert min(state["right"], state["wrong"], state["streak"], *state["typed_wrong"].values(), 0) == 0
    if state["mode"] == "test":
        assert state["score"] + len(state["wrong"]) == state["idx"]
    if state["mode"] == "study" and state["phase"] == "match":
        waiting = set(state["queue"]) | set(state["round"]["words"])
        assert len(waiting) + state["matched"] == state["total"]


def _play_to_the_end(player: Player, rng: random.Random) -> None:
    for _ in range(MAX_STEPS):
        state = player.turn.state
        if game_model(player.turn).finished:
            return
        action = _any_action(rng) if rng.random() < 0.15 else _likely_action(player.turn, rng)
        try:
            player.turn = game.act(state["step"], action, player.env)
        except FlashcardsError:
            unchanged = game.current(player.env)
            assert unchanged is not None and unchanged.state == state
        _check_state(player.turn.state)
    raise AssertionError("the game never finished")


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("mode", ["deep", "review", "reviewin", "test", "match", "study", "general"])
def test_any_mix_of_actions_reaches_the_end(player: Player, mode: GameMode, seed: int) -> None:
    rng = random.Random(seed)
    set_id = player.create(text=_deck(rng))
    player.create("Другой", "extra1 - запас1\nextra2 - запас2\nextra3 - запас3")
    player.start(mode, set_id)
    _play_to_the_end(player, rng)
    state = player.turn.state
    assert game_model(player.turn).percent == 100
    cards = library.set_details(set_id, player.uow_factory).cards
    counted = (sum(card.times_correct for card in cards), sum(card.times_wrong for card in cards))
    if state["mode"] == "learn":
        assert counted == (state["right"], state["wrong"])
    if state["mode"] == "test":
        assert counted == (state["score"], len(state["wrong"]))
    assert library.overview(TODAY, player.uow_factory).streak.days == 1


@pytest.mark.parametrize("seed", range(4))
def test_pauses_and_new_words_do_not_break_learning(player: Player, seed: int) -> None:
    rng = random.Random(seed)
    set_id = player.create(text=_deck(rng))
    words = player.start("deep", set_id).state["words"]
    for number in range(MAX_STEPS):
        state = player.turn.state
        if state["finished"]:
            break
        if number % 7 == 3:
            library.add_terms(set_id, f"later{number} - потом{number}", player.uow_factory)
            game.pause(state["step"], player.env)
            player.turn = game.resume(set_id, player.env)
        elif state["pending"]:
            player.act("continue")
        elif rng.random() < 0.25:
            player.answer_wrong()
        else:
            player.answer_right()
    assert player.turn.state["finished"] and player.turn.state["words"] == words
    cards = library.set_details(set_id, player.uow_factory).cards
    assert (
        sum(card.times_correct for card in cards)
        == player.turn.state["right"]
        == words * len(player.turn.state["stages"])
    )
    assert all(card.times_correct == 0 for card in cards if card.term.startswith("later"))
