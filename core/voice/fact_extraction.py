from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ExtractedFact:
    key: str
    value: str


_RU_BOUNDARY = r"(.+?)(?=[.,!?]|\s+(?:и|а|но)\b|$)"
_UK_BOUNDARY = r"(.+?)(?=[.,!?]|\s+(?:і|та|а|але)\b|$)"
_EN_BOUNDARY = r"(.+?)(?=[.,!?]|\s+and\b|$)"

_NAME_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"меня зовут\s+" + _RU_BOUNDARY, re.IGNORECASE),
    "uk": re.compile(r"мене звати\s+" + _UK_BOUNDARY, re.IGNORECASE),
    "en": re.compile(r"\bmy name is\s+" + _EN_BOUNDARY, re.IGNORECASE),
}

_LOCATION_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"я жив[уё]\s+в\s+" + _RU_BOUNDARY, re.IGNORECASE),
    "uk": re.compile(r"я живу\s+в\s+" + _UK_BOUNDARY, re.IGNORECASE),
    "en": re.compile(r"\bi live in\s+" + _EN_BOUNDARY, re.IGNORECASE),
}

_LIKES_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"я люблю\s+" + _RU_BOUNDARY, re.IGNORECASE),
    "uk": re.compile(r"я люблю\s+" + _UK_BOUNDARY, re.IGNORECASE),
    "en": re.compile(r"\bi like\s+" + _EN_BOUNDARY, re.IGNORECASE),
}

_WORK_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"я работаю\s+" + _RU_BOUNDARY, re.IGNORECASE),
    "uk": re.compile(r"я працюю\s+" + _UK_BOUNDARY, re.IGNORECASE),
    "en": re.compile(r"\bi work\s+" + _EN_BOUNDARY, re.IGNORECASE),
}

_PATTERNS: tuple[tuple[str, dict[str, re.Pattern[str]]], ...] = (
    ("name", _NAME_PATTERNS),
    ("location", _LOCATION_PATTERNS),
    ("likes", _LIKES_PATTERNS),
    ("work", _WORK_PATTERNS),
)


def extract_facts(text: str, language: str) -> list[ExtractedFact]:
    facts: list[ExtractedFact] = []
    for key, patterns in _PATTERNS:
        pattern = patterns.get(language)
        if pattern is None:
            continue
        match = pattern.search(text)
        if not match:
            continue
        value = match.group(1).strip(" .,!?…")
        if value:
            facts.append(ExtractedFact(key=key, value=value))
    return facts
