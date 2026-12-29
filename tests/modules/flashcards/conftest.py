from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import pytest

from modules.flashcards import game, library
from modules.flashcards.game import GameEnvironment, GameMode, Turn
from modules.flashcards.play import Action, ActionName, Side
from modules.flashcards.uow import FlashcardsUnitOfWork

FRUIT = "apple - яблоко\npear - груша\nplum - слива\ncherry - вишня"
TODAY = date(2026, 12, 29)


@dataclass
class Player:
    uow_factory: Callable[[], FlashcardsUnitOfWork]
    now: float = 1000.0
    today: date = TODAY
    env: GameEnvironment = field(init=False)
    turn: Turn = field(init=False)

    def __post_init__(self) -> None:
        self.env = GameEnvironment(
            uow_factory=self.uow_factory, rng=random.Random(1), clock=lambda: self.now, today=lambda: self.today
        )

    def skip_days(self, count: int) -> None:
        self.today += timedelta(days=count)

    def create(self, title: str = "Фрукты", text: str = FRUIT, lang: str | None = None) -> int:
        return library.create_set(title, text, lang, self.uow_factory).set_id

    def start(self, mode: GameMode, set_id: int = 0) -> Turn:
        self.turn = game.start(mode, set_id, self.env)
        return self.turn

    def act(
        self, name: ActionName, index: int | None = None, side: Side | None = None, text: str | None = None
    ) -> Turn:
        self.turn = game.act(self.turn.state["step"], Action(name, index, side, text), self.env)
        return self.turn

    def expected(self) -> str:
        current = self.turn.state["current"]
        card = self.turn.cards[current["card"]]
        return card.definition if current.get("dir", "t2d") == "t2d" else card.term

    def answer_right(self) -> Turn:
        current = self.turn.state["current"]
        if current.get("kind") == "choice":
            return self.act("choose", index=current["answer"])
        return self.act("answer", text=self.expected())

    def answer_wrong(self) -> Turn:
        current = self.turn.state["current"]
        if current.get("kind") == "choice":
            return self.act("choose", index=(current["answer"] + 1) % len(current["options"]))
        return self.act("answer", text="совсем не то")

    def pair_round(self, swap: frozenset[int] = frozenset()) -> Turn:
        current = self.turn.state["round"]
        words, right = current["words"], current["right"]
        targets = {card_id: right.index(card_id) for card_id in words}
        swapped = [card_id for card_id in words if card_id in swap]
        rotated = [targets[card_id] for card_id in [*swapped[1:], *swapped[:1]]]
        targets.update(zip(swapped, rotated, strict=True))
        for index, card_id in enumerate(words):
            self.act("pick", index=index, side="word")
            self.act("pick", index=targets[card_id], side="translation")
        return self.act("check")


@pytest.fixture
def uow_factory(tmp_path: Path) -> Callable[[], FlashcardsUnitOfWork]:
    db_path = tmp_path / "flashcards.db"
    return lambda: FlashcardsUnitOfWork(db_path)


@pytest.fixture
def player(uow_factory: Callable[[], FlashcardsUnitOfWork]) -> Player:
    return Player(uow_factory)
