from __future__ import annotations

from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.i18n import t
from core.models import CommandStatus
from modules.office_writer import dispatcher as office_dispatcher
from modules.office_writer import messages
from modules.office_writer.bridge_client import OfficeWriterUnavailableError
from modules.office_writer.command_parser import ParsedWriterCommand


class _FakeBridge:
    def __init__(self, response: dict[str, Any] | None = None, *, fail_on: str | None = None) -> None:
        self.response: dict[str, Any] = response if response is not None else {"status": "success", "data": {}}
        self.fail_on = fail_on
        self.ensure_calls: int = 0
        self.sent: list[tuple[str, dict[str, Any]]] = []

    async def ensure_bridge_running(self) -> None:
        self.ensure_calls += 1
        if self.fail_on == "ensure":
            raise OfficeWriterUnavailableError("bridge down")

    async def send_command(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.sent.append((action, params))
        if self.fail_on == "send":
            raise OfficeWriterUnavailableError("socket closed")
        return self.response


def _install(
    monkeypatch: pytest.MonkeyPatch,
    parsed: ParsedWriterCommand | None,
    bridge: _FakeBridge,
) -> list[str]:
    seen: list[str] = []

    async def _parse(text: str) -> ParsedWriterCommand | None:
        seen.append(text)
        return parsed

    monkeypatch.setattr(office_dispatcher.command_parser, "parse_command", _parse)
    monkeypatch.setattr(office_dispatcher, "office_writer_bridge_client", bridge)
    return seen


SUCCESS_CASES: list[tuple[str, dict[str, Any], dict[str, Any], str]] = [
    ("open_document", {"path": "a.odt"}, {"opened": "a.odt"}, "Открыт a.odt"),
    ("save_document", {}, {}, "Документ сохранён"),
    ("close_document", {}, {}, "Документ закрыт"),
    ("undo", {}, {}, "Действие отменено"),
    ("redo", {}, {}, "Действие повторено"),
    ("insert_text", {"text": "привет"}, {}, "Готово"),
    ("replace_selection", {"text": "x"}, {}, "Готово"),
    ("delete_selection", {}, {}, "Выделенное удалено"),
    ("set_format", {"bold": True}, {}, "Форматирование применено"),
    ("insert_heading", {"text": "Глава", "level": 1}, {}, "Заголовок добавлен"),
    ("list_headings", {}, {"headings": []}, "В документе нет заголовков."),
    (
        "list_headings",
        {},
        {"headings": [{"level": 1, "text": "Введение"}, {"level": 2, "text": "Цели"}]},
        "Структура документа: Введение;   Цели",
    ),
    ("insert_list", {}, {}, "Список добавлен"),
    ("insert_page_break", {}, {}, "Разрыв страницы вставлен"),
    ("insert_table", {"rows": 2, "columns": 2}, {}, "Таблица вставлена"),
    ("table_insert_row", {}, {}, "Добавлено"),
    ("table_insert_column", {}, {}, "Добавлено"),
    ("table_delete_row", {}, {}, "Удалено"),
    ("table_delete_column", {}, {}, "Удалено"),
    ("future_action", {}, {}, "Готово."),
]


@pytest.mark.parametrize(("action", "params", "data", "expected"), SUCCESS_CASES)
async def test_success_message_per_action(
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    params: dict[str, Any],
    data: dict[str, Any],
    expected: str,
) -> None:
    bridge = _FakeBridge({"status": "success", "data": data})
    seen = _install(monkeypatch, ParsedWriterCommand(action=action, params=params), bridge)

    assert await office_dispatcher.process_word_command("фраза") == expected
    assert seen == ["фраза"]
    assert bridge.ensure_calls == 1
    assert bridge.sent == [(action, params)]


async def test_success_with_missing_data_uses_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge({"status": "success", "data": None})
    _install(monkeypatch, ParsedWriterCommand(action="open_document", params={}), bridge)

    assert await office_dispatcher.process_word_command("открой") == "Открыт документ"


async def test_unparsed_text_never_touches_bridge(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge()
    _install(monkeypatch, None, bridge)

    assert await office_dispatcher.process_word_command("абракадабра") == "Не понял, что нужно сделать в Writer."
    assert bridge.ensure_calls == 0
    assert bridge.sent == []


@pytest.mark.parametrize("fail_on", ["ensure", "send"])
async def test_bridge_unavailable_returns_retry_message(monkeypatch: pytest.MonkeyPatch, fail_on: str) -> None:
    bridge = _FakeBridge(fail_on=fail_on)
    _install(monkeypatch, ParsedWriterCommand(action="open_document", params={}), bridge)

    assert await office_dispatcher.process_word_command("открой") == t(messages.UNAVAILABLE)
    assert bridge.sent == ([] if fail_on == "ensure" else [("open_document", {})])


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        ({"status": "error", "message": "Файл не найден"}, "Файл не найден"),
        ({"status": "error", "message": ""}, "неизвестная ошибка"),
        ({}, "неизвестная ошибка"),
    ],
)
async def test_bridge_rejection_message_is_relayed(
    monkeypatch: pytest.MonkeyPatch, response: dict[str, Any], expected: str
) -> None:
    _install(monkeypatch, ParsedWriterCommand(action="open_document", params={}), _FakeBridge(response))

    assert await office_dispatcher.process_word_command("открой") == expected


def test_register_commands_registers_single_safe_command() -> None:
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    assert dispatcher.is_registered("word_command")
    assert dispatcher.is_dangerous("word_command") is False
    assert [descriptor.name for descriptor in dispatcher.list_commands()] == ["word_command"]


async def test_dispatch_routes_text_to_module(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge()
    seen = _install(monkeypatch, ParsedWriterCommand(action="save_document", params={}), bridge)
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    response = await dispatcher.dispatch("word_command", {"text": "сохрани"})

    assert response.status == CommandStatus.EXECUTED
    assert response.message == "Документ сохранён"
    assert seen == ["сохрани"]


@pytest.mark.parametrize("params", [{}, {"text": ""}, {"text": None}])
async def test_dispatch_without_text_fails(monkeypatch: pytest.MonkeyPatch, params: dict[str, Any]) -> None:
    bridge = _FakeBridge()
    seen = _install(monkeypatch, None, bridge)
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    response = await dispatcher.dispatch("word_command", params)

    assert response.status == CommandStatus.FAILED
    assert "text" in response.message
    assert seen == []
