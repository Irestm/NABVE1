from __future__ import annotations

import pytest

from core.voice.command_chain import one_command
from core.voice.intent import interpret
from modules.multi_command_parser import split_commands


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("открой стим и открой телеграм", "ru", False),
        ("закрой стим и открой телеграм", "ru", False),
        ("открой браузер и выключи компьютер", "ru", False),
        ("відкрий стім і відкрий телеграм", "uk", False),
        ("open steam and open discord", "en", False),
        ("открой папку кот и пёс дома", "ru", True),
    ],
)
def test_opening_several_things_is_several_commands(text: str, language: str, expected: bool) -> None:
    parts = split_commands(text, language)
    assert len(parts) == 2
    assert one_command(text, parts, language, interpret) is expected
