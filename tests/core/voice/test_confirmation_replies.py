from __future__ import annotations

import pytest

from core.voice.intent import is_affirmative, is_negative


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("не", "ru"),
        ("не перезагружай", "ru"),
        ("давай не будем", "ru"),
        ("два", "ru"),
        ("еда", "ru"),
        ("дай подумать", "ru"),
        ("да нет", "ru"),
        ("давай потом", "ru"),
        ("может быть", "ru"),
        ("не вопрос, но не сейчас", "ru"),
        ("не виконуй", "uk"),
        ("ні", "uk"),
        ("можливо пізніше", "uk"),
        ("absolutely not", "en"),
        ("of course not", "en"),
        ("maybe later", "en"),
        ("yes but not now", "en"),
        ("go back", "en"),
        ("", "ru"),
    ],
)
def test_refusal_or_doubt_is_not_a_yes(text: str, language: str) -> None:
    assert not is_affirmative(text, language)


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("да", "ru"),
        ("да, давай", "ru"),
        ("Ну да, выключай.", "ru"),
        ("конечно", "ru"),
        ("не вопрос", "ru"),
        ("не против", "ru"),
        ("так", "uk"),
        ("не заперечую", "uk"),
        ("yes please", "en"),
        ("sure, go ahead", "en"),
        ("why not", "en"),
        ("no problem", "en"),
    ],
)
def test_clear_agreement_is_a_yes(text: str, language: str) -> None:
    assert is_affirmative(text, language)


@pytest.mark.parametrize(
    ("text", "language"),
    [("не надо", "ru"), ("never", "en"), ("don't", "en"), ("потом", "ru"), ("ні, не треба", "uk")],
)
def test_refusals_are_negative(text: str, language: str) -> None:
    assert is_negative(text, language)
