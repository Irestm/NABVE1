"""Spoken replies in every language the assistant answers in.

A reply is a `Message` constant in the `messages.py` of the module that owns
it; a missing translation is a type error, not a surprise at run time. `t`
renders it in the language of the current turn, which the voice and text
pipelines set with `language_scope`; a button in the UI takes it from the
interface (core/api/language.py). Outside both, replies are Russian."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Literal, get_args

from core.env import env

Language = Literal["ru", "uk", "en"]

LANGUAGES: tuple[Language, ...] = get_args(Language)
DEFAULT_LANGUAGE: Language = "ru"
_UNSUPPORTED_LANGUAGE: Language = "en"

ANSWER_LANGUAGE_PROMPTS: dict[Language, str] = {
    "ru": "на русском",
    "uk": "на украинском",
    "en": "на английском",
}

_current: ContextVar[Language] = ContextVar("reply_language", default=DEFAULT_LANGUAGE)


@dataclass(frozen=True)
class Message:
    ru: str
    uk: str
    en: str


@dataclass(frozen=True)
class Plural:
    """Forms for 1, 2-4 and 5+ in Russian and Ukrainian, for 1 and the rest
    in English."""

    ru: tuple[str, str, str]
    uk: tuple[str, str, str]
    en: tuple[str, str]


def supported(language: str) -> Language:
    return next((known for known in LANGUAGES if known == language), _UNSUPPORTED_LANGUAGE)


def reply_language() -> Language:
    return _current.get()


@contextmanager
def language_scope(language: str) -> Iterator[None]:
    """Follows asyncio.run and asyncio.to_thread, but not threads started by
    hand."""
    token = _current.set(supported(language))
    try:
        yield
    finally:
        _current.reset(token)


def _resolve(language: str | None) -> Language:
    return reply_language() if language is None else supported(language)


def t(message: Message, language: str | None = None, /, **params: object) -> str:
    template: str = getattr(message, _resolve(language))
    return template.format(**params)


def plural(forms: Plural, count: int, language: str | None = None, /) -> str:
    resolved = _resolve(language)
    number = abs(count)
    if resolved == "en":
        return forms.en[0 if number == 1 else 1]
    words = forms.ru if resolved == "ru" else forms.uk
    if 11 <= number % 100 <= 14:
        return words[2]
    last_digit = number % 10
    return words[0 if last_digit == 1 else 1 if 2 <= last_digit <= 4 else 2]


def announcement_language() -> Language:
    """For speech nobody asked for just now (a timer, a finished install):
    there is no turn to take the language from."""
    return supported(env.response_language_override or DEFAULT_LANGUAGE)
