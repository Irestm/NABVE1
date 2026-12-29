from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

LEARN_GOAL = 2
PROBLEM_SET_ID = 0

State = dict[str, Any]


class FlashcardsError(ValueError):
    pass


class NotFoundError(LookupError):
    pass


class StaleGameError(RuntimeError):
    pass


@dataclass(frozen=True)
class Card:
    id: int
    term: str
    definition: str
    times_correct: int = 0
    times_wrong: int = 0
    lang: str | None = None

    @property
    def learned(self) -> bool:
        return self.times_correct >= LEARN_GOAL and self.times_correct > self.times_wrong


@dataclass(frozen=True)
class StudySet:
    id: int
    title: str
    lang: str | None = None


@dataclass(frozen=True)
class StreakRecord:
    days: int = 0
    last_day: date | None = None
