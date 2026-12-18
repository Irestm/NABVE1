from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from core.voice.phrase_matching import fuzzy_matches_any


@dataclass(frozen=True)
class Command:
    """`guessed`: picked by a small local model or by a loose resemblance,
    wrong often enough that the user is asked before it runs."""

    name: str
    params: dict[str, Any]
    guessed: bool = False


@dataclass(frozen=True)
class Utterance:
    """What the user said: as transcribed, and lowercased without
    punctuation, which is what every rule matches against."""

    text: str
    normalized: str
    language: str


Rule = Callable[[Utterance], Command | None]

Patterns = dict[str, re.Pattern[str]]
Phrases = dict[str, set[str]]


def normalize(text: str) -> str:
    return re.sub(r"[^\w\s']", "", text, flags=re.UNICODE).strip().lower()


def match_pattern(utterance: Utterance, patterns: Patterns) -> re.Match[str] | None:
    pattern = patterns.get(utterance.language)
    return pattern.match(utterance.normalized) if pattern is not None else None


def says_any(utterance: Utterance, phrases: Phrases) -> bool:
    """Fuzzy: tolerates speech recognition noise and stray words."""
    return fuzzy_matches_any(utterance.normalized, phrases.get(utterance.language, set()))


def contains_any(utterance: Utterance, words: dict[str, set[str]] | dict[str, tuple[str, ...]]) -> bool:
    return any(word in utterance.normalized for word in words.get(utterance.language, ()))


def phrase_rule(command_name: str, phrases: Phrases) -> Rule:
    """A command without parameters, triggered by a fixed set of phrases."""

    def rule(utterance: Utterance) -> Command | None:
        return Command(name=command_name, params={}) if says_any(utterance, phrases) else None

    return rule


def exact_phrase_rule(command_name: str, phrases: Phrases) -> Rule:
    def rule(utterance: Utterance) -> Command | None:
        if utterance.normalized not in phrases.get(utterance.language, set()):
            return None
        return Command(name=command_name, params={})

    return rule


def pattern_rule(command_name: str, patterns: Patterns, param: str, *, prefix: str = "") -> Rule:
    """A command whose single parameter is the pattern's first group."""

    def rule(utterance: Utterance) -> Command | None:
        match = match_pattern(utterance, patterns)
        if match is None:
            return None
        return Command(name=command_name, params={param: f"{prefix}{match.group(1).strip()}"})

    return rule
