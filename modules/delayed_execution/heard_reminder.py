from __future__ import annotations

import re

from modules.delayed_execution.command_parser import DelaySpec, extract_delay

_OPENING = re.compile(
    r"^\s*(?P<verb>напомни(?:те)?|напомню|нагадай(?:те)?|нагадаю)\b(?P<me>\s+(?:мне|мені))?\s+",
    re.IGNORECASE,
)
_DAY = re.compile(
    r"(?P<preposition>(?:во?|у)\s+)?"
    r"(?:(?P<weekday>понедельник|вторник|сред[уа]|четверг|пятниц[уа]|суббот[уа]|воскресенье|"
    r"понеділок|вівторок|серед[уа]|четвер|п['’ʼ]ятниц[юя]|субот[уа]|неділ[юя])"
    r"|(?:сегодня|завтра|послезавтра|сьогодні|післязавтра)|\d{1,2}\s+[а-яіїє]{3,}(?:я|а|ня|ого))\b[\s,]*",
    re.IGNORECASE,
)
_CLOCK = re.compile(
    r"(?:\d{1,2}[:.]\d{2}|(?:двадцать\s+|двадцять\s+)?(?!через\b)\w+\s+(?:час(?:а|ов)?|годин[аиіу]?))\b", re.IGNORECASE
)
_IMPERATIVES: dict[str, str] = {"напомню": "Напомни", "нагадаю": "Нагадай"}
_ACCUSATIVE: dict[str, str] = {
    "среда": "среду",
    "пятница": "пятницу",
    "суббота": "субботу",
    "середа": "середу",
    "субота": "суботу",
    "неділя": "неділю",
}


def _repaired(text: str) -> str | None:
    opening = _OPENING.match(text)
    if opening is None:
        return None
    verb = _IMPERATIVES.get(opening["verb"].lower(), opening["verb"])
    rest = text[opening.end() :]
    day = _DAY.match(rest)
    if day is not None:
        named = day.group().strip(" ,\t\n")
        weekday = day["weekday"]
        if weekday is not None:
            word = weekday.lower()
            word = re.sub(r"ятниця$", "ятницю", _ACCUSATIVE.get(word, word))
            named = f"{day['preposition'] or 'в '}{word}"
        after = rest[day.end() :]
        rest = f"{named} {'в ' if _CLOCK.match(after) else ''}{after}"
    repaired = f"{verb}{opening['me'] or ''} {rest}"
    return None if repaired.split() == text.split() else repaired


def extract_heard_reminder(text: str, language: str) -> DelaySpec | None:
    """A reminder that speech recognition has slightly spoilt: "напомню
    воскресенье 12 часов" for "напомни в воскресенье в 12 часов". None when
    the phrase needed no repair or still names no time. It is a guess, so the
    caller asks before saving."""
    repaired = _repaired(text)
    if repaired is None:
        return None
    delay = extract_delay(repaired, language)
    return delay if isinstance(delay, DelaySpec) else None
