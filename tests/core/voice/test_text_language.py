from __future__ import annotations

import pytest

from core.voice.text_language import detect_text_language


@pytest.mark.parametrize(
    ("text", "preferred", "expected"),
    [
        ("open steam", "ru", "en"),
        ("what is the weather", "ru", "en"),
        ("open телеграм", "ru", "en"),
        ("youtube", "ru", "ru"),
        ("открой стим", "uk", "ru"),
        ("запусти стим", "uk", "uk"),
        ("запусти стим", "ru", "ru"),
        ("відкрий стім", "ru", "uk"),
        ("привет", "en", "ru"),
        ("iphone что это", "ru", "ru"),
        ("123", "en", "en"),
        ("", "uk", "uk"),
    ],
)
def test_language_of_a_typed_message(text: str, preferred: str, expected: str) -> None:
    assert detect_text_language(text, preferred) == expected
