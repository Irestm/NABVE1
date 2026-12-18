from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from modules.delayed_execution.spoken_numbers import Token, parse_number

_OFFSETS: tuple[tuple[tuple[str, ...], int], ...] = (
    (("the", "day", "after", "tomorrow"), 2),
    (("day", "after", "tomorrow"), 2),
    (("послезавтра",), 2),
    (("післязавтра",), 2),
    (("завтра",), 1),
    (("tomorrow",), 1),
    (("сегодня",), 0),
    (("сьогодні",), 0),
    (("today",), 0),
)
_SLAVIC_WEEKDAYS: dict[str, int] = {
    "понедельник": 0,
    "понеділок": 0,
    "вторник": 1,
    "вівторок": 1,
    "среду": 2,
    "середу": 2,
    "четверг": 3,
    "четвер": 3,
    "пятницу": 4,
    "п'ятницю": 4,
    "субботу": 5,
    "суботу": 5,
    "воскресенье": 6,
    "неділю": 6,
}
_ENGLISH_WEEKDAYS: dict[str, int] = {
    name: number
    for number, name in enumerate(("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"))
}
_MONTHS: dict[str, int] = {
    name: number
    for names in (
        "января февраля марта апреля мая июня июля августа сентября октября ноября декабря",
        "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня",
        "january february march april may june july august september october november december",
    )
    for number, name in enumerate(names.split(), start=1)
}
_ENGLISH_MONTHS: frozenset[str] = frozenset(name for name in _MONTHS if name.isascii())
_THIS: frozenset[str] = frozenset(
    {"этот", "эту", "это", "ближайший", "ближайшую", "ближайшее", "цей", "цю", "найближчий", "найближчу", "this"}
)
_NEXT: frozenset[str] = frozenset({"следующий", "следующую", "следующее", "наступний", "наступну", "next"})
_WHEN_PREPOSITIONS: frozenset[str] = frozenset({"в", "во", "у", "on"})
_OTHER_PREPOSITIONS: frozenset[str] = frozenset(
    [
        "на",
        "до",
        "к",
        "ко",
        "с",
        "со",
        "о",
        "об",
        "про",
        "после",
        "за",
        "від",
        "з",
        "із",
        "зі",
        "по",
        "під",
        "після",
        "every",
        "for",
        "by",
        "until",
        "till",
        "since",
        "from",
        "about",
        "of",
        "before",
        "after",
    ]
)
_DAY_OF_MONTH_WORD = "числа"
_ORDINAL_SUFFIXES: frozenset[str] = frozenset({"st", "nd", "rd", "th", "го", "ого", "е"})
_YEAR_WORDS: frozenset[str] = frozenset({"года", "год", "г", "року", "рік", "р"})
_NUMERIC_DATE = re.compile(r"(\d{1,2})\.(\d{2})")
_YEAR = re.compile(r"20\d{2}")
_MAX_YEARS_AHEAD = 10
_NIGHT_ENDS_AT = 5

_SLAVIC_ORDINAL_STEMS: dict[str, int] = {
    "перв": 1,
    "перш": 1,
    "втор": 2,
    "друг": 2,
    "трет": 3,
    "четверт": 4,
    "пят": 5,
    "п'ят": 5,
    "шест": 6,
    "шост": 6,
    "седьм": 7,
    "сьом": 7,
    "восьм": 8,
    "девят": 9,
    "дев'ят": 9,
    "десят": 10,
    "одиннадцат": 11,
    "одинадцят": 11,
    "двенадцат": 12,
    "дванадцят": 12,
    "тринадцат": 13,
    "тринадцят": 13,
    "четырнадцат": 14,
    "чотирнадцят": 14,
    "пятнадцат": 15,
    "п'ятнадцят": 15,
    "шестнадцат": 16,
    "шістнадцят": 16,
    "семнадцат": 17,
    "сімнадцят": 17,
    "восемнадцат": 18,
    "вісімнадцят": 18,
    "девятнадцат": 19,
    "дев'ятнадцят": 19,
    "двадцат": 20,
    "двадцят": 20,
    "тридцат": 30,
    "тридцят": 30,
}
_SLAVIC_ORDINAL = re.compile(r"(?P<stem>.+?)(?:ого|ьего|ього|ое|ье|е|є)")
_ENGLISH_ORDINALS: dict[str, int] = {
    name: number
    for number, name in enumerate(
        [
            "first",
            "second",
            "third",
            "fourth",
            "fifth",
            "sixth",
            "seventh",
            "eighth",
            "ninth",
            "tenth",
            "eleventh",
            "twelfth",
            "thirteenth",
            "fourteenth",
            "fifteenth",
            "sixteenth",
            "seventeenth",
            "eighteenth",
            "nineteenth",
            "twentieth",
        ],
        start=1,
    )
} | {"thirtieth": 30}
_TENS: dict[str, int] = {
    "двадцать": 20,
    "двадцять": 20,
    "twenty": 20,
    "тридцать": 30,
    "тридцять": 30,
    "thirty": 30,
}

_RECURRING_RE = re.compile(
    r"\b(?:(?:кажд(?:ый|ую|ое|ые)|кожн(?:ий|ого|у|ої|і)|every)\s+\w+|по\s+(?:понедельникам|вторникам|средам|"
    r"четвергам|пятницам|субботам|воскресеньям|понеділках|вівторках|середах|четвергах|п['’ʼ]ятницях|суботах|неділях)|"
    r"ежедневно|еженедельно|ежемесячно|щодня|щотижня|щомісяця|daily|weekly|monthly)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SpokenDate:
    """A day named in the phrase: tokens[start..end], the preposition
    included. Exactly one way of naming it is filled in."""

    start: int
    end: int
    offset: int | None = None
    weekday: int | None = None
    next_week: bool = False
    day: int | None = None
    month: int | None = None
    year: int | None = None
    for_purpose: bool = False

    def at(self, hour: int, minute: int, reference: datetime) -> datetime | None:
        """The nearest such day whose `hour:minute` is still ahead; None when
        the day doesn't exist or has passed."""
        clock = time(hour, minute)
        today = reference.date()
        if self.offset is not None:
            target = datetime.combine(today + timedelta(days=self.offset), clock)
            if target > reference:
                return target
            return target + timedelta(days=1) if hour < _NIGHT_ENDS_AT else None
        if self.weekday is not None:
            if self.next_week:
                monday = today + timedelta(days=7 - today.weekday())
                return datetime.combine(monday + timedelta(days=self.weekday), clock)
            target = datetime.combine(today + timedelta(days=(self.weekday - today.weekday()) % 7), clock)
            return target if target > reference else target + timedelta(days=7)
        return next(
            (target for target in self._calendar_days(today, clock) if target is not None and target > reference), None
        )

    def _calendar_days(self, today: date, clock: time) -> list[datetime | None]:
        assert self.day is not None
        if self.month is None:
            months = [
                (today.year + (today.month - 1 + step) // 12, (today.month - 1 + step) % 12 + 1) for step in range(3)
            ]
        elif self.year is not None:
            months = [(self.year, self.month)]
        else:
            months = [(today.year + step, self.month) for step in range(9)]
        return [_moment(year, month, self.day, clock) for year, month in months]


def _moment(year: int, month: int, day: int, clock: time) -> datetime | None:
    try:
        return datetime.combine(date(year, month, day), clock)
    except ValueError:
        return None


def is_recurring(text: str) -> bool:
    return _RECURRING_RE.search(text) is not None


def find_dates(tokens: list[Token], reference: datetime) -> list[SpokenDate]:
    """Every day named as "when". One that belongs to the matter itself
    ("билеты на пятницу", "до 25 декабря") is left out, except after "на" and
    "for", which are marked `for_purpose` for the caller to judge."""
    found: list[SpokenDate] = []
    index = 0
    while index < len(tokens):
        match = _date_at(tokens, index, reference)
        if match is None:
            index += 1
            continue
        found.append(match)
        index = match.end + 1
    return found


def _date_at(tokens: list[Token], index: int, reference: datetime) -> SpokenDate | None:
    word = tokens[index].text
    if word in ("на", "for"):
        return _named_day(tokens, index, index + 1, True, reference)
    if word in _WHEN_PREPOSITIONS:
        return _named_day(tokens, index, index + 1, False, reference)
    if index > 0 and tokens[index - 1].text in _OTHER_PREPOSITIONS:
        return None
    return _named_day(tokens, index, index, False, reference)


def _named_day(
    tokens: list[Token], start: int, index: int, for_purpose: bool, reference: datetime
) -> SpokenDate | None:
    for phrase, offset in _OFFSETS:
        if tuple(token.text for token in tokens[index : index + len(phrase)]) == phrase:
            return SpokenDate(start, index + len(phrase) - 1, offset=offset, for_purpose=for_purpose)

    weekday_index = index
    next_week = False
    if index < len(tokens) and tokens[index].text in _THIS | _NEXT:
        next_week = tokens[index].text in _NEXT
        weekday_index += 1
    if weekday_index < len(tokens):
        word = tokens[weekday_index].text
        weekday = _ENGLISH_WEEKDAYS.get(word)
        if weekday is None and index > start:
            weekday = _SLAVIC_WEEKDAYS.get(word)
        if weekday is not None:
            return SpokenDate(start, weekday_index, weekday=weekday, next_week=next_week, for_purpose=for_purpose)
    return _calendar_day(tokens, start, index, for_purpose, reference)


def _calendar_day(
    tokens: list[Token], start: int, index: int, for_purpose: bool, reference: datetime
) -> SpokenDate | None:
    if index < len(tokens) and tokens[index].text == "the":
        index += 1
    if index >= len(tokens):
        return None

    word = tokens[index].text
    numeric = _NUMERIC_DATE.fullmatch(word)
    if numeric is not None:
        day, month = int(numeric[1]), int(numeric[2])
        if not (1 <= day <= 31 and 1 <= month <= 12):
            return None
        return _with_year(tokens, SpokenDate(start, index, day=day, month=month, for_purpose=for_purpose), reference)

    if word in _ENGLISH_MONTHS:
        counted = _day_number(tokens, index + 1)
        if counted is None:
            return None
        found = SpokenDate(start, counted[1] - 1, day=counted[0], month=_MONTHS[word], for_purpose=for_purpose)
        return _with_year(tokens, found, reference)

    counted = _day_number(tokens, index)
    if counted is None:
        return None
    day, index = counted
    if index < len(tokens) and tokens[index].text == "of":
        index += 1
    if index >= len(tokens):
        return None
    if tokens[index].text == _DAY_OF_MONTH_WORD:
        return SpokenDate(start, index, day=day, for_purpose=for_purpose)
    named_month = _MONTHS.get(tokens[index].text)
    if named_month is None:
        return None
    return _with_year(tokens, SpokenDate(start, index, day=day, month=named_month, for_purpose=for_purpose), reference)


def _day_number(tokens: list[Token], index: int) -> tuple[int, int] | None:
    if index >= len(tokens):
        return None
    ordinal = _ordinal(tokens[index].text)
    end = index + 1
    if ordinal is None and tokens[index].text in _TENS and end < len(tokens):
        unit = _ordinal(tokens[end].text)
        if unit is not None and unit < 10:
            ordinal = _TENS[tokens[index].text] + unit
            end += 1
    if ordinal is None:
        number = parse_number(tokens, index)
        if number is None or not number.value.is_integer():
            return None
        ordinal, end = int(number.value), number.end
        if end < len(tokens) and tokens[end].text in _ORDINAL_SUFFIXES:
            end += 1
    return (ordinal, end) if 1 <= ordinal <= 31 else None


def _ordinal(word: str) -> int | None:
    if word in _ENGLISH_ORDINALS:
        return _ENGLISH_ORDINALS[word]
    match = _SLAVIC_ORDINAL.fullmatch(word)
    return _SLAVIC_ORDINAL_STEMS.get(match["stem"]) if match is not None else None


def _with_year(tokens: list[Token], found: SpokenDate, reference: datetime) -> SpokenDate:
    """A bare "2000" after a date may be an amount, so a number counts as a
    year only when it is a near one or is followed by the word "год"."""
    index = found.end + 1
    if index >= len(tokens) or not _YEAR.fullmatch(tokens[index].text):
        return found
    year = int(tokens[index].text)
    named = index + 1 < len(tokens) and tokens[index + 1].text in _YEAR_WORDS
    if not named and not reference.year <= year <= reference.year + _MAX_YEARS_AHEAD:
        return found
    return SpokenDate(
        found.start,
        index + 1 if named else index,
        day=found.day,
        month=found.month,
        year=year,
        for_purpose=found.for_purpose,
    )
