from __future__ import annotations

import pytest

from core.voice.intent import Command, interpret
from core.voice.intent.interpreter import RULES


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("открой видео с котиками", Command("open_media", {"kind": "video", "query": "с котиками"})),
        ("открой фитнес трекер", Command("fitness_activate_context", {})),
        ("открой интерфейс", Command("show_window", {})),
        ("открой на ютубе котиков", Command("youtube_search_and_play", {"query": "котиков"})),
        ("открой блокнот", Command("open_app", {"target": "блокнот"})),
        ("нажми далее", Command("installer_click_button", {"button": "next"})),
        ("нажми сохранить", Command("ui_action", {"raw_text": "сохранить"})),
        ("увеличь громкость до 50", Command("set_volume", {"percent": "50"})),
        ("увеличь громкость на 10", Command("change_volume", {"delta_percent": "10"})),
        ("уменьши громкость на 10", Command("change_volume", {"delta_percent": "-10"})),
        ("уменьши свою громкость на 10", Command("change_assistant_volume", {"delta_percent": "-10"})),
        ("громкость видео 30", Command("youtube_set_volume", {"percent": "30"})),
        ("закрой фигму", Command("close_app", {"target": "фигму"})),
    ],
)
def test_specific_phrase_wins_over_the_general_one(text: str, expected: Command) -> None:
    assert interpret(text, "ru") == expected


def test_figma_command_keeps_the_original_text() -> None:
    assert interpret("Создай Фрейм, 100 на 50!", "ru") == Command("figma_command", {"text": "Создай Фрейм, 100 на 50!"})


@pytest.mark.parametrize("text", ["", "   ", "?!"])
def test_text_without_words_is_not_a_command(text: str) -> None:
    assert interpret(text, "ru") is None


def test_unsupported_language_matches_nothing() -> None:
    assert interpret("открой блокнот", "de") is None


def test_no_rule_is_listed_twice() -> None:
    assert len(set(RULES)) == len(RULES)
