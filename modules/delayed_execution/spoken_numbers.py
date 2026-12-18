from __future__ import annotations

import re
from dataclasses import dataclass

_UNITS: dict[str, int] = {
    "один": 1,
    "одна": 1,
    "одну": 1,
    "одно": 1,
    "одне": 1,
    "one": 1,
    "два": 2,
    "две": 2,
    "дві": 2,
    "two": 2,
    "три": 3,
    "three": 3,
    "четыре": 4,
    "чотири": 4,
    "four": 4,
    "пять": 5,
    "п'ять": 5,
    "five": 5,
    "шесть": 6,
    "шість": 6,
    "six": 6,
    "семь": 7,
    "сім": 7,
    "seven": 7,
    "восемь": 8,
    "вісім": 8,
    "eight": 8,
    "девять": 9,
    "дев'ять": 9,
    "nine": 9,
}

_TEENS: dict[str, int] = {
    "десять": 10,
    "ten": 10,
    "одиннадцать": 11,
    "одинадцять": 11,
    "eleven": 11,
    "двенадцать": 12,
    "дванадцять": 12,
    "twelve": 12,
    "тринадцать": 13,
    "тринадцять": 13,
    "thirteen": 13,
    "четырнадцать": 14,
    "чотирнадцять": 14,
    "fourteen": 14,
    "пятнадцать": 15,
    "п'ятнадцять": 15,
    "fifteen": 15,
    "шестнадцать": 16,
    "шістнадцять": 16,
    "sixteen": 16,
    "семнадцать": 17,
    "сімнадцять": 17,
    "seventeen": 17,
    "восемнадцать": 18,
    "вісімнадцять": 18,
    "eighteen": 18,
    "девятнадцать": 19,
    "дев'ятнадцять": 19,
    "nineteen": 19,
    "сто": 100,
    "hundred": 100,
}

_TENS: dict[str, int] = {
    "двадцать": 20,
    "двадцять": 20,
    "twenty": 20,
    "тридцать": 30,
    "тридцять": 30,
    "thirty": 30,
    "сорок": 40,
    "forty": 40,
    "пятьдесят": 50,
    "п'ятдесят": 50,
    "fifty": 50,
    "шестьдесят": 60,
    "шістдесят": 60,
    "sixty": 60,
    "семьдесят": 70,
    "сімдесят": 70,
    "seventy": 70,
    "восемьдесят": 80,
    "вісімдесят": 80,
    "eighty": 80,
    "девяносто": 90,
    "дев'яносто": 90,
    "ninety": 90,
}

_UK_HOUR_ORDINALS: dict[str, int] = {
    "першій": 1,
    "другій": 2,
    "третій": 3,
    "четвертій": 4,
    "п'ятій": 5,
    "шостій": 6,
    "сьомій": 7,
    "восьмій": 8,
    "дев'ятій": 9,
    "десятій": 10,
    "одинадцятій": 11,
    "дванадцятій": 12,
    "тринадцятій": 13,
    "чотирнадцятій": 14,
    "п'ятнадцятій": 15,
    "шістнадцятій": 16,
    "сімнадцятій": 17,
    "вісімнадцятій": 18,
    "дев'ятнадцятій": 19,
    "двадцятій": 20,
}

_DIGITS_RE = re.compile(r"\d+(?:[.,]\d+)?")
_TOKEN_RE = re.compile(r"\d+(?:[.:,]\d+)?|[^\W\d_]+(?:'[^\W\d_]+)*")
_APOSTROPHES = str.maketrans({"’": "'", "ʼ": "'", "`": "'", "ё": "е"})


@dataclass(frozen=True)
class Token:
    text: str
    start: int
    end: int


@dataclass(frozen=True)
class SpokenNumber:
    value: float
    end: int


def tokenize(text: str) -> list[Token]:
    """Lower-cased word and number tokens with their spans in `text`; the
    normalisation keeps every character in place, so a span always cuts
    the original phrase."""
    normalized = text.lower().translate(_APOSTROPHES)
    return [Token(match.group(0), match.start(), match.end()) for match in _TOKEN_RE.finditer(normalized)]


def parse_number(tokens: list[Token], index: int) -> SpokenNumber | None:
    """A number written in digits ("2", "1.5") or said in words, compound
    ones included ("двадцять п'ять", "twenty five"), starting at `index`."""
    if index >= len(tokens):
        return None
    word = tokens[index].text
    if _DIGITS_RE.fullmatch(word):
        return SpokenNumber(float(word.replace(",", ".")), index + 1)
    if word in _UNITS:
        return SpokenNumber(_UNITS[word], index + 1)
    if word in _TEENS:
        return SpokenNumber(_TEENS[word], index + 1)
    if word in _TENS:
        following = tokens[index + 1].text if index + 1 < len(tokens) else ""
        if following in _UNITS:
            return SpokenNumber(_TENS[word] + _UNITS[following], index + 2)
        return SpokenNumber(_TENS[word], index + 1)
    return None


def parse_uk_hour_ordinal(tokens: list[Token], index: int) -> SpokenNumber | None:
    """ "о сьомій", "о двадцять першій": Ukrainian names a clock hour with a
    feminine ordinal, which is a time on its own, without "годині"."""
    if index >= len(tokens):
        return None
    word = tokens[index].text
    if word in _UK_HOUR_ORDINALS:
        return SpokenNumber(_UK_HOUR_ORDINALS[word], index + 1)
    following = tokens[index + 1].text if index + 1 < len(tokens) else ""
    if word == "двадцять" and following in _UK_HOUR_ORDINALS and _UK_HOUR_ORDINALS[following] < 4:
        return SpokenNumber(20 + _UK_HOUR_ORDINALS[following], index + 2)
    return None
