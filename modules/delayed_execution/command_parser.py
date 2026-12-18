from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from modules.delayed_execution.spoken_dates import SpokenDate, find_dates
from modules.delayed_execution.spoken_numbers import Token, parse_number, parse_uk_hour_ordinal, tokenize

_RELATIVE_TRIGGERS: frozenset[str] = frozenset({"через", "спустя", "in", "after"})
_CLOCK_TRIGGERS: frozenset[str] = frozenset({"в", "во", "у", "о", "об", "at"})
_ORDINAL_TRIGGERS: frozenset[str] = frozenset({"о", "об"})
_REMINDER_OPENING: frozenset[str] = frozenset(
    [
        "напомни",
        "напомните",
        "мне",
        "нагадай",
        "нагадайте",
        "мені",
        "remind",
        "me",
        "пожалуйста",
        "будь",
        "ласка",
        "please",
        "поставь",
        "постав",
        "напоминание",
        "нагадування",
        "schedule",
        "set",
        "a",
        "reminder",
        "запиши",
        "добавь",
        "додай",
        "в",
        "планировщик",
        "планувальник",
        "add",
        "to",
        "the",
        "planner",
    ]
)
_CONNECTORS: frozenset[str] = frozenset({"и", "і", "й", "та", "and"})
_NOT_A_DELAY: frozenset[str] = frozenset(
    {
        "последние",
        "последних",
        "последнюю",
        "прошлые",
        "прошлую",
        "прошлый",
        "останні",
        "останню",
        "минулі",
        "первые",
        "перші",
        "last",
        "past",
        "first",
        "the",
        "this",
        "these",
        "those",
    }
)

_UNIT_PATTERNS: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(r"сек|секунд\w*|sec|secs|seconds?"), 1),
    (re.compile(r"мин|минут\w*|минутк\w*|хв|хвилин\w*|хвилинк\w*|min|mins|minutes?"), 60),
    (re.compile(r"час|часа|часов|часик\w*|часок|годин[аиуі]?|годинк\w*|hours?|hrs?"), 3600),
)

_FIXED_DURATIONS: tuple[tuple[tuple[str, ...], int], ...] = (
    (("a", "quarter", "of", "an", "hour"), 900),
    (("quarter", "of", "an", "hour"), 900),
    (("half", "an", "hour"), 1800),
    (("a", "half", "hour"), 1800),
    (("half", "a", "minute"), 30),
    (("пол", "часа"), 1800),
    (("пол", "минуты"), 30),
    (("пів", "години"), 1800),
    (("пів", "хвилини"), 30),
    (("четверть", "часа"), 900),
    (("чверть", "години"), 900),
    (("полчаса",), 1800),
    (("полчасика",), 1800),
    (("полминуты",), 30),
    (("півгодини",), 1800),
    (("півхвилини",), 30),
)

_QUANTITY_WORDS: tuple[tuple[tuple[str, ...], float], ...] = (
    (("a", "couple", "of"), 2),
    (("couple", "of"), 2),
    (("полтора",), 1.5),
    (("полторы",), 1.5),
    (("півтора",), 1.5),
    (("півтори",), 1.5),
    (("пару",), 2),
    (("пара",), 2),
    (("a",), 1),
    (("an",), 1),
)

_HALF_SUFFIXES: tuple[tuple[str, ...], ...] = (
    ("с", "половиной"),
    ("з", "половиною"),
    ("з", "половиной"),
    ("and", "a", "half"),
)

_HOUR_WORDS: frozenset[str] = frozenset(
    {"час", "часа", "часов", "годині", "годину", "година", "години", "o'clock", "oclock"}
)
_MINUTE_WORD = re.compile(r"минут\w*|хвилин\w*|minutes?")
_CLOCK_DIGITS = re.compile(r"(?P<hh>\d{1,2})(?P<sep>[:.])(?P<mm>\d{2})")


class _DayPart(Enum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"
    NIGHT = "night"
    AM = "am"
    PM = "pm"


_DAY_PARTS: tuple[tuple[tuple[str, ...], _DayPart], ...] = (
    (("in", "the", "morning"), _DayPart.AM),
    (("in", "the", "afternoon"), _DayPart.PM),
    (("in", "the", "evening"), _DayPart.PM),
    (("at", "night"), _DayPart.NIGHT),
    (("a", "m"), _DayPart.AM),
    (("p", "m"), _DayPart.PM),
    (("am",), _DayPart.AM),
    (("pm",), _DayPart.PM),
    (("утра",), _DayPart.MORNING),
    (("ранку",), _DayPart.MORNING),
    (("дня",), _DayPart.AFTERNOON),
    (("вечера",), _DayPart.EVENING),
    (("вечора",), _DayPart.EVENING),
    (("ночи",), _DayPart.NIGHT),
    (("ночі",), _DayPart.NIGHT),
)

_MIDNIGHT: frozenset[str] = frozenset({"полночь", "опівночі", "midnight"})
_NOON: frozenset[str] = frozenset({"полдень", "опівдні", "noon", "midday"})
_SAME_MOMENT = timedelta(minutes=5)
_SELF_STANDING_TIMES: frozenset[str] = frozenset({"опівночі", "опівдні"})


@dataclass(frozen=True)
class DelaySpec:
    """`seconds` is None when the user named a clock time instead of a delay;
    `dated` is set when a day was named with it."""

    run_at: datetime
    remainder: str
    seconds: int | None = None
    dated: bool = False


@dataclass(frozen=True)
class UnclearDelay:
    """The phrase clearly says "later" ("через несколько минут", "в 25:00")
    but not when: running it right away would do what the user explicitly
    asked not to, so the caller has to refuse instead."""

    marker: str
    remainder: str


@dataclass(frozen=True)
class _Match:
    start: int
    end: int


@dataclass(frozen=True)
class _Duration(_Match):
    seconds: float


@dataclass(frozen=True)
class _Clock(_Match):
    hour: int
    minute: int


@dataclass(frozen=True)
class _Unclear(_Match):
    pass


def _words(tokens: list[Token], index: int, phrase: tuple[str, ...]) -> bool:
    if index + len(phrase) > len(tokens):
        return False
    return all(tokens[index + offset].text == word for offset, word in enumerate(phrase))


def _unit_seconds(tokens: list[Token], index: int) -> int | None:
    if index >= len(tokens):
        return None
    for pattern, seconds in _UNIT_PATTERNS:
        if pattern.fullmatch(tokens[index].text):
            return seconds
    return None


def _half_suffix(tokens: list[Token], index: int) -> int | None:
    for phrase in _HALF_SUFFIXES:
        if _words(tokens, index, phrase):
            return index + len(phrase)
    return None


def _quantity(tokens: list[Token], index: int) -> tuple[float, int] | None:
    number = parse_number(tokens, index)
    if number is not None:
        return number.value, number.end
    for phrase, value in _QUANTITY_WORDS:
        if _words(tokens, index, phrase):
            return value, index + len(phrase)
    return None


def _segment(tokens: list[Token], index: int) -> tuple[float, int] | None:
    """One "<count> <unit>" piece of a delay: "2 часа", "полтора часа",
    "два с половиной часа", "an hour and a half", "полчаса", "час"."""
    for phrase, seconds in _FIXED_DURATIONS:
        if _words(tokens, index, phrase):
            return float(seconds), index + len(phrase)

    count = 1.0
    unit_index = index
    quantity = _quantity(tokens, index)
    half_taken = False
    if quantity is not None and _unit_seconds(tokens, index) is None:
        count, unit_index = quantity
        after_half = _half_suffix(tokens, unit_index)
        if after_half is not None:
            count += 0.5
            unit_index = after_half
            half_taken = True

    unit = _unit_seconds(tokens, unit_index)
    if unit is None:
        return None
    end = unit_index + 1
    if not half_taken:
        after_half = _half_suffix(tokens, end)
        if after_half is not None:
            count += 0.5
            end = after_half
    return count * unit, end


def _parse_relative(tokens: list[Token], trigger: int) -> _Duration | _Unclear | None:
    total = 0.0
    end = trigger + 1
    parsed = False
    while True:
        segment = _segment(tokens, end)
        if segment is None and parsed and end < len(tokens) and tokens[end].text in _CONNECTORS:
            segment = _segment(tokens, end + 1)
        if segment is None:
            break
        total += segment[0]
        end = segment[1]
        parsed = True
    if parsed:
        return _Duration(trigger, end - 1, total)

    for offset in range(1, 4):
        index = trigger + offset
        if index >= len(tokens) or tokens[index].text in _NOT_A_DELAY:
            return None
        if _unit_seconds(tokens, index) is not None or any(_words(tokens, index, p) for p, _ in _FIXED_DURATIONS):
            return _Unclear(trigger, index)
    return None


def _day_part(tokens: list[Token], index: int) -> tuple[_DayPart, int] | None:
    for phrase, part in _DAY_PARTS:
        if _words(tokens, index, phrase):
            return part, index + len(phrase)
    return None


def _apply_day_part(hour: int, part: _DayPart | None) -> int | None:
    if part is None:
        return hour if hour <= 23 else None
    if part in (_DayPart.AM, _DayPart.PM) and not 1 <= hour <= 12:
        return None
    if part is _DayPart.AM or part is _DayPart.MORNING:
        if hour > 12:
            return None
        return 0 if hour == 12 else hour
    if part is _DayPart.PM or part is _DayPart.EVENING:
        if hour > 23:
            return None
        return hour + 12 if hour < 12 else hour
    if part is _DayPart.AFTERNOON:
        if hour > 23:
            return None
        return hour + 12 if 1 <= hour <= 6 else hour
    if hour == 12:
        return 0
    if hour > 23:
        return None
    return hour + 12 if 9 <= hour <= 11 else hour


def _clock_start(tokens: list[Token], trigger: int) -> tuple[int, int | None, int, bool, bool] | None:
    """(hour, minute, next index, written with a colon, said as an hour
    ordinal) for whatever follows a clock trigger, before any "часов" or
    "вечера" that would make it a time."""
    index = trigger + 1
    if index >= len(tokens):
        return None
    word = tokens[index].text
    digits = _CLOCK_DIGITS.fullmatch(word)
    if digits is not None:
        return int(digits.group("hh")), int(digits.group("mm")), index + 1, digits.group("sep") == ":", False
    ordinal = parse_uk_hour_ordinal(tokens, index)
    if ordinal is not None and tokens[trigger].text in _ORDINAL_TRIGGERS:
        return int(ordinal.value), None, ordinal.end, False, True
    number = parse_number(tokens, index)
    if number is not None and number.value.is_integer():
        return int(number.value), None, number.end, False, False
    if word == "час" and _day_part(tokens, index + 1) is not None:
        return 1, None, index + 1, False, False
    return None


def _parse_clock(tokens: list[Token], trigger: int) -> _Clock | _Unclear | None:
    start = _clock_start(tokens, trigger)
    if start is None:
        return None
    hour, minute, index, with_colon, ordinal = start

    hour_word = index < len(tokens) and tokens[index].text in _HOUR_WORDS
    if hour_word:
        index += 1
        if minute is None:
            minutes = parse_number(tokens, index)
            if minutes is not None and minutes.end < len(tokens) and _MINUTE_WORD.fullmatch(tokens[minutes.end].text):
                minute = int(minutes.value)
                index = minutes.end + 1
    day_part = _day_part(tokens, index)
    if day_part is not None:
        index = day_part[1]

    at_end = index == len(tokens)
    is_time = with_colon or hour_word or ordinal or day_part is not None
    if not is_time and tokens[trigger].text == "at":
        is_time = at_end or minute is not None
    if not is_time:
        return None

    resolved_hour = _apply_day_part(hour, day_part[0] if day_part is not None else None)
    resolved_minute = minute or 0
    if resolved_hour is None or resolved_minute > 59:
        return _Unclear(trigger, index - 1)
    return _Clock(trigger, index - 1, resolved_hour, resolved_minute)


def _parse_noon_or_midnight(tokens: list[Token], index: int) -> _Clock | None:
    word = tokens[index].text
    if word not in _MIDNIGHT and word not in _NOON:
        return None
    has_trigger = index > 0 and tokens[index - 1].text in _CLOCK_TRIGGERS
    if not has_trigger and word not in _SELF_STANDING_TIMES:
        return None
    start = index - 1 if has_trigger else index
    return _Clock(start, index, 0 if word in _MIDNIGHT else 12, 0)


def _strip_spans(text: str, spans: list[tuple[int, int]]) -> str:
    result = text
    for start, end in sorted(spans, reverse=True):
        result = f"{result[:start]} {result[end:]}"
    return re.sub(r"\s{2,}", " ", result).strip(" ,.;—-")


def _date_of(dates: list[SpokenDate], tokens: list[Token], clock: _Clock) -> SpokenDate | None:
    """The day the clock time belongs to: said next to it, or right after
    "напомни". Any other day is part of the matter itself."""
    for found in dates:
        opens = all(token.text in _REMINDER_OPENING for token in tokens[: found.start])
        if opens and found.end < clock.start:
            return found
        if not found.for_purpose and (found.end + 1 == clock.start or clock.end + 1 == found.start):
            return found
    return None


def _find(tokens: list[Token]) -> tuple[_Duration | _Clock | None, _Unclear | None]:
    """A relative delay wins over a clock time said elsewhere in the phrase; an
    unreadable marker only matters if nothing readable was found."""
    clock: _Clock | None = None
    unclear: _Unclear | None = None
    for index, token in enumerate(tokens):
        found: _Duration | _Clock | _Unclear | None = None
        if token.text in _RELATIVE_TRIGGERS:
            found = _parse_relative(tokens, index)
        if found is None and token.text in _CLOCK_TRIGGERS:
            found = _parse_clock(tokens, index)
        if found is None:
            found = _parse_noon_or_midnight(tokens, index)
        if isinstance(found, _Duration):
            return found, None
        if isinstance(found, _Clock) and clock is None:
            clock = found
        if isinstance(found, _Unclear) and unclear is None:
            unclear = found
    return clock, unclear


def _adjacent_clock(tokens: list[Token], duration: _Duration) -> _Clock | None:
    for index, token in enumerate(tokens):
        if token.text not in _CLOCK_TRIGGERS:
            continue
        clock = _parse_clock(tokens, index)
        if isinstance(clock, _Clock) and (clock.end + 1 == duration.start or duration.end + 1 == clock.start):
            return clock
    return None


def extract_delay(text: str, language: str, *, now: datetime | None = None) -> DelaySpec | UnclearDelay | None:
    """Pulls a time marker out of `text` and returns when to run whatever is
    left; UnclearDelay when a marker is there but can't be read; None when
    there is no marker, or nothing is left once it is removed. `language` is
    not used: a misdetected language must not make a delay go unnoticed, so
    every supported language is recognised at once."""
    reference = now or datetime.now()
    tokens = tokenize(text)
    found, unclear = _find(tokens)

    if found is None:
        if unclear is None:
            return None
        span = (tokens[unclear.start].start, tokens[unclear.end].end)
        remainder = _strip_spans(text, [span])
        return UnclearDelay(marker=text[span[0] : span[1]], remainder=remainder) if remainder else None

    spans = [(tokens[found.start].start, tokens[found.end].end)]
    if isinstance(found, _Duration):
        seconds = round(found.seconds)
        remainder = _strip_spans(text, spans)
        if seconds <= 0 or not remainder:
            return None
        run_at = reference + timedelta(seconds=seconds)
        clock = _adjacent_clock(tokens, found)
        if clock is not None:
            start, end = min(found.start, clock.start), max(found.end, clock.end)
            both = (tokens[start].start, tokens[end].end)
            remainder = _strip_spans(text, [both])
            if not remainder:
                return None
            named = run_at.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)
            if abs(named - run_at) > _SAME_MOMENT:
                return UnclearDelay(marker=text[both[0] : both[1]], remainder=remainder)
            return DelaySpec(run_at=max(named, reference), remainder=remainder)
        return DelaySpec(run_at=run_at, remainder=remainder, seconds=seconds)

    spoken_date = _date_of(find_dates(tokens, reference), tokens, found)
    if spoken_date is not None:
        date_span = (tokens[spoken_date.start].start, tokens[spoken_date.end].end)
        spans.append(date_span)
        remainder = _strip_spans(text, spans)
        if not remainder:
            return None
        moment = spoken_date.at(found.hour, found.minute, reference)
        if moment is None:
            return UnclearDelay(marker=text[date_span[0] : date_span[1]], remainder=remainder)
        return DelaySpec(run_at=moment, remainder=remainder, dated=True)

    target = reference.replace(hour=found.hour, minute=found.minute, second=0, microsecond=0)
    if target <= reference:
        target += timedelta(days=1)
    remainder = _strip_spans(text, spans)
    return DelaySpec(run_at=target, remainder=remainder) if remainder else None
