from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

_QUIET_PEAK = 0.03
_CLIPPED_LEVEL = 0.99
_CLIPPED_SHARE = 0.005

MIN_SAMPLES = 8
_LARGE_MODEL_MIN_GAIN = 2


@dataclass(frozen=True)
class Variant:
    """One way to recognise speech. `model_size` None is the usual model."""

    use_hint: bool
    model_size: str | None = None


@dataclass(frozen=True)
class Score:
    variant: Variant
    errors: int
    words: int
    heard: tuple[str, ...]

    @property
    def accuracy(self) -> int:
        return max(0, round(100 * (1 - self.errors / self.words))) if self.words else 0


def words_of(text: str) -> list[str]:
    return re.sub(r"[^\w\s'-]", " ", text.lower().replace("ё", "е").replace("’", "'")).split()


def word_errors(expected: str, heard: str) -> int:
    """The number of words to insert, delete or replace."""
    target, actual = words_of(expected), words_of(heard)
    row = list(range(len(actual) + 1))
    for index, word in enumerate(target, start=1):
        previous, row[0] = row[0], index
        for column, other in enumerate(actual, start=1):
            previous, row[column] = (
                row[column],
                min(row[column] + 1, row[column - 1] + 1, previous + (word != other)),
            )
    return row[-1]


def score(variant: Variant, pairs: list[tuple[str, str]]) -> Score:
    return Score(
        variant=variant,
        errors=sum(word_errors(expected, heard) for expected, heard in pairs),
        words=sum(len(words_of(expected)) for expected, _heard in pairs),
        heard=tuple(heard for _expected, heard in pairs),
    )


def choose(scores: list[Score]) -> Score:
    """The fewest errors; on a tie the hint stays on. The larger model is
    slower and takes video memory, so it has to win clearly."""

    def rank(candidate: Score) -> tuple[int, bool, bool]:
        handicap = _LARGE_MODEL_MIN_GAIN if candidate.variant.model_size else 0
        return candidate.errors + handicap, candidate.variant.model_size is not None, not candidate.variant.use_hint

    return min(scores, key=rank)


def loudness_problem(audio: np.ndarray) -> str | None:
    if audio.size == 0:
        return "quiet"
    level = np.abs(audio)
    if float(level.max()) < _QUIET_PEAK:
        return "quiet"
    return "clipped" if float((level >= _CLIPPED_LEVEL).mean()) > _CLIPPED_SHARE else None
