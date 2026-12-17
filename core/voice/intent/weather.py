from __future__ import annotations

import re

from core.voice.intent.rules import Command, Rule, Utterance, contains_any

_TRIGGER_WORDS: dict[str, set[str]] = {
    "ru": {"погода", "погоду", "погоде", "погодка"},
    "uk": {"погода", "погоду", "погоді"},
    "en": {"weather"},
}

_WHEN_MARKERS: dict[str, dict[str, str]] = {
    "ru": {
        "послезавтра": "day_after_tomorrow",
        "завтра": "tomorrow",
        "позавчера": "day_before_yesterday",
        "вчера": "yesterday",
        "сегодня": "today",
    },
    "uk": {
        "післязавтра": "day_after_tomorrow",
        "завтра": "tomorrow",
        "позавчора": "day_before_yesterday",
        "вчора": "yesterday",
        "сьогодні": "today",
    },
    "en": {
        "day after tomorrow": "day_after_tomorrow",
        "tomorrow": "tomorrow",
        "day before yesterday": "day_before_yesterday",
        "yesterday": "yesterday",
        "today": "today",
    },
}

_RELATIVE_DAYS_PATTERNS: dict[str, tuple[re.Pattern[str], re.Pattern[str]]] = {
    "ru": (
        re.compile(r"через\s+(\d+)\s+(?:день|дня|дней)\b"),
        re.compile(r"(\d+)\s+(?:день|дня|дней)\s+назад\b"),
    ),
    "uk": (
        re.compile(r"через\s+(\d+)\s+дн\w*\b"),
        re.compile(r"(\d+)\s+дн\w*\s+тому\b"),
    ),
    "en": (
        re.compile(r"\bin\s+(\d+)\s+days?\b"),
        re.compile(r"(\d+)\s+days?\s+ago\b"),
    ),
}

_WHEN_PREPOSITIONS: dict[str, str] = {"ru": "на", "uk": "на", "en": "for"}

_CITY_PATTERNS: dict[str, re.Pattern[str]] = {
    "ru": re.compile(r"(?:^|\s)(?:во|в|на)\s+([а-яё][а-яё\- ]*?)(?:\s+(?:сегодня|завтра|послезавтра))?$"),
    "uk": re.compile(r"(?:^|\s)(?:в|у|на)\s+([а-яіїєґ][а-яіїєґ\- ]*?)(?:\s+(?:сьогодні|завтра|післязавтра))?$"),
    "en": re.compile(r"(?:^|\s)in\s+([a-z][a-z\- ]*?)(?:\s+(?:today|tomorrow))?$"),
}


def _extract_day(normalized: str, language: str) -> tuple[str, str]:
    """(day, the words that named it). The words are "" if no day was
    mentioned, which means today."""
    for marker, day in _WHEN_MARKERS.get(language, {}).items():
        if marker in normalized:
            return day, marker
    patterns = _RELATIVE_DAYS_PATTERNS.get(language)
    if patterns is None:
        return "today", ""
    forward, backward = patterns
    if match := forward.search(normalized):
        return match.group(1), match.group(0)
    if match := backward.search(normalized):
        return f"-{match.group(1)}", match.group(0)
    return "today", ""


def _extract_city(normalized: str, language: str, day_words: str) -> str:
    """The words naming the day are cut out first, so that "на завтра"
    isn't taken for a place."""
    pattern = _CITY_PATTERNS.get(language)
    if pattern is None:
        return ""
    if day_words:
        preposition = _WHEN_PREPOSITIONS.get(language, "")
        optional_preposition = rf"(?:{re.escape(preposition)}\s+)?" if preposition else ""
        normalized = re.sub(rf"{optional_preposition}{re.escape(day_words)}\b", " ", normalized)
        normalized = re.sub(r"\s+", " ", normalized).strip()
    match = pattern.search(normalized)
    return match.group(1).strip() if match else ""


def _get_weather(utterance: Utterance) -> Command | None:
    if not contains_any(utterance, _TRIGGER_WORDS):
        return None
    day, day_words = _extract_day(utterance.normalized, utterance.language)
    city = _extract_city(utterance.normalized, utterance.language, day_words)
    return Command(name="weather_get", params={"city": city, "when": day})


RULES: tuple[Rule, ...] = (_get_weather,)
