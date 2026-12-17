from __future__ import annotations

import ast
import asyncio
import importlib
import re
from collections.abc import Iterator
from pathlib import Path
from string import Formatter
from typing import Any

import pytest

from core import i18n, system_messages
from core.dispatcher import build_dispatcher
from core.i18n import Message, Plural, language_scope, plural, t
from modules.ai_bridge.system_prompt import persona_instruction

_ROOT = Path(__file__).resolve().parents[2]
_CYRILLIC = re.compile("[а-яёіїєґ]", re.IGNORECASE)
_RUSSIAN_ONLY = re.compile("[ыэёъ]", re.IGNORECASE)
_INTERFACE_ONLY = {"modules/ai_bridge/__init__.py", "modules/board_games/http_api.py"}
_INTERFACE_LABELS = ("«Ассистент»", "«Закончить дискуссию»")


def _catalogue_modules() -> list[str]:
    files = [
        *_ROOT.glob("core/**/messages.py"),
        *_ROOT.glob("modules/**/messages.py"),
        _ROOT / "core/system_messages.py",
    ]
    return sorted(".".join(path.relative_to(_ROOT).with_suffix("").parts) for path in files)


def _entries(name: str, value: Any) -> Iterator[tuple[str, Message]]:
    if isinstance(value, Message):
        yield name, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _entries(f"{name}[{key}]", item)


def _catalogue() -> list[tuple[str, Message]]:
    return [
        entry
        for module in _catalogue_modules()
        for name, value in vars(importlib.import_module(module)).items()
        for entry in _entries(f"{module}.{name}", value)
    ]


def _fields(template: str) -> set[str]:
    return {field for _, field, _, _ in Formatter().parse(template) if field is not None}


def _without_labels(text: str) -> str:
    for label in _INTERFACE_LABELS:
        text = text.replace(label, "")
    return text


@pytest.mark.parametrize(("name", "message"), _catalogue())
def test_every_reply_is_translated(name: str, message: Message) -> None:
    assert message.ru.strip() and message.uk.strip() and message.en.strip()
    assert _fields(message.ru) == _fields(message.uk) == _fields(message.en)
    assert not _CYRILLIC.search(_without_labels(message.en))
    assert not _RUSSIAN_ONLY.search(_without_labels(message.uk))


def test_language_tables_kept_outside_the_catalogue_cover_every_language() -> None:
    incomplete: list[str] = []
    for package in ("core", "modules"):
        for path in (_ROOT / package).rglob("announce.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Dict):
                    keys = {key.value for key in node.keys if isinstance(key, ast.Constant)}
                    if {"ru", "uk"} <= keys and "en" not in keys:
                        incomplete.append(f"{path.relative_to(_ROOT)}:{node.lineno}")
    assert incomplete == []


def test_commands_do_not_answer_with_untranslated_text() -> None:
    """A spoken reply is the "message" a command handler returns."""
    literals: set[str] = set()
    for package in ("core", "modules"):
        for path in (_ROOT / package).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not isinstance(node, ast.Dict):
                    continue
                for key, value in zip(node.keys, node.values):
                    if not (isinstance(key, ast.Constant) and key.value == "message"):
                        continue
                    if any(
                        isinstance(part, ast.Constant) and isinstance(part.value, str) and _CYRILLIC.search(part.value)
                        for part in ast.walk(value)
                    ):
                        literals.add(path.relative_to(_ROOT).as_posix())
    assert literals == _INTERFACE_ONLY


def test_reply_language_follows_the_scope() -> None:
    assert t(system_messages.DONE) == "Готово."
    with language_scope("en"):
        assert t(system_messages.DONE) == "Done."
        assert t(system_messages.SOUND_OFF, "uk") == "Звук вимкнено."
        assert asyncio.run(asyncio.to_thread(t, system_messages.DONE)) == "Done."
    assert t(system_messages.DONE) == "Готово."


def test_an_unsupported_language_falls_back_to_english() -> None:
    assert t(system_messages.SOUND_ON, "de") == "Sound is on."


def test_braces_in_a_value_are_not_treated_as_a_template() -> None:
    assert t(system_messages.FOLDER_CREATED, "en", path="/tmp/{x}") == "Folder /tmp/{x} created."


@pytest.mark.parametrize(
    ("count", "ru", "uk", "en"),
    [
        (1, "день", "день", "day"),
        (3, "дня", "дні", "days"),
        (5, "дней", "днів", "days"),
        (11, "дней", "днів", "days"),
        (22, "дня", "дні", "days"),
    ],
)
def test_plural_forms(count: int, ru: str, uk: str, en: str) -> None:
    days = Plural(("день", "дня", "дней"), ("день", "дні", "днів"), ("day", "days"))
    assert [plural(days, count, language) for language in i18n.LANGUAGES] == [ru, uk, en]


@pytest.mark.parametrize(
    ("language", "expected"),
    [("ru", "Экран заблокирован."), ("uk", "Екран заблоковано."), ("en", "The screen is locked.")],
)
def test_a_command_answers_in_the_language_of_the_turn(
    language: str, expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Adapter:
        def lock_screen(self) -> None: ...

    monkeypatch.setattr("core.dispatcher.get_os_adapter", _Adapter)
    dispatcher = build_dispatcher()
    with language_scope(language):
        response = asyncio.run(dispatcher.dispatch("lock_screen", {}))
    assert response.message == expected


def test_the_ai_is_told_the_answer_language_only_when_it_is_not_russian() -> None:
    assert "на русском" not in persona_instruction()
    with language_scope("uk"):
        assert "на украинском" in persona_instruction()


def test_background_announcements_use_the_chosen_language(monkeypatch: pytest.MonkeyPatch) -> None:
    with language_scope("uk"):
        assert i18n.announcement_language() == "ru"
        monkeypatch.setattr(i18n, "env", i18n.env.model_copy(update={"response_language_override": "en"}))
        assert i18n.announcement_language() == "en"
