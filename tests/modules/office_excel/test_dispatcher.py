from __future__ import annotations

from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.i18n import t
from core.models import CommandStatus
from modules.office_excel import dispatcher as office_dispatcher
from modules.office_excel import messages
from modules.office_excel.bridge_client import OfficeExcelUnavailableError
from modules.office_excel.command_parser import ParsedExcelCommand


class _FakeBridge:
    def __init__(self, response: dict[str, Any] | None = None, *, fail_on: str | None = None) -> None:
        self.response: dict[str, Any] = response if response is not None else {"status": "success", "data": {}}
        self.fail_on = fail_on
        self.ensure_calls: int = 0
        self.sent: list[tuple[str, dict[str, Any]]] = []

    async def ensure_bridge_running(self) -> None:
        self.ensure_calls += 1
        if self.fail_on == "ensure":
            raise OfficeExcelUnavailableError("bridge down")

    async def send_command(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.sent.append((action, params))
        if self.fail_on == "send":
            raise OfficeExcelUnavailableError("socket closed")
        return self.response


def _install(
    monkeypatch: pytest.MonkeyPatch,
    parsed: ParsedExcelCommand | None,
    bridge: _FakeBridge,
) -> list[str]:
    seen: list[str] = []

    async def _parse(text: str) -> ParsedExcelCommand | None:
        seen.append(text)
        return parsed

    monkeypatch.setattr(office_dispatcher.command_parser, "parse_command", _parse)
    monkeypatch.setattr(office_dispatcher, "office_excel_bridge_client", bridge)
    return seen


SUCCESS_CASES: list[tuple[str, dict[str, Any], dict[str, Any], str]] = [
    ("open_spreadsheet", {}, {"opened": "b.ods"}, "Открыт b.ods"),
    ("save_spreadsheet", {}, {}, "Таблица сохранена"),
    ("close_spreadsheet", {}, {}, "Таблица закрыта"),
    ("calc_undo", {}, {}, "Действие отменено"),
    ("calc_redo", {}, {}, "Действие повторено"),
    ("set_cell_value", {"cell": "A1", "value": "5"}, {}, "Готово"),
    ("clear_range", {"range": "A1:B2"}, {}, "Очищено"),
    ("set_formula", {"cell": "C1", "formula": "=SUM(A1:B1)"}, {}, "Формула вставлена"),
    ("set_cell_format", {}, {}, "Форматирование применено"),
    ("sheet_insert_row", {}, {}, "Добавлено"),
    ("sheet_insert_column", {}, {}, "Добавлено"),
    ("sheet_delete_row", {}, {}, "Удалено"),
    ("sheet_delete_column", {}, {}, "Удалено"),
    ("sheet_add", {}, {"name": "Итоги"}, "Добавлен лист Итоги"),
    ("sheet_add", {}, {}, "Добавлен лист"),
    ("sheet_rename", {}, {}, "Лист переименован"),
    ("sheet_switch", {}, {}, "Переключено на другой лист"),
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
    seen = _install(monkeypatch, ParsedExcelCommand(action=action, params=params), bridge)

    assert await office_dispatcher.process_excel_command("фраза") == expected
    assert seen == ["фраза"]
    assert bridge.ensure_calls == 1
    assert bridge.sent == [(action, params)]


async def test_success_with_missing_data_uses_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge({"status": "success", "data": None})
    _install(monkeypatch, ParsedExcelCommand(action="open_spreadsheet", params={}), bridge)

    assert await office_dispatcher.process_excel_command("открой") == "Открыт файл"


async def test_unparsed_text_never_touches_bridge(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge()
    _install(monkeypatch, None, bridge)

    assert await office_dispatcher.process_excel_command("абракадабра") == "Не понял, что нужно сделать в Calc."
    assert bridge.ensure_calls == 0
    assert bridge.sent == []


@pytest.mark.parametrize("fail_on", ["ensure", "send"])
async def test_bridge_unavailable_returns_retry_message(monkeypatch: pytest.MonkeyPatch, fail_on: str) -> None:
    bridge = _FakeBridge(fail_on=fail_on)
    _install(monkeypatch, ParsedExcelCommand(action="open_spreadsheet", params={}), bridge)

    assert await office_dispatcher.process_excel_command("открой") == t(messages.UNAVAILABLE)
    assert bridge.sent == ([] if fail_on == "ensure" else [("open_spreadsheet", {})])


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
    _install(monkeypatch, ParsedExcelCommand(action="open_spreadsheet", params={}), _FakeBridge(response))

    assert await office_dispatcher.process_excel_command("открой") == expected


def test_register_commands_registers_single_safe_command() -> None:
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    assert dispatcher.is_registered("excel_command")
    assert dispatcher.is_dangerous("excel_command") is False
    assert [descriptor.name for descriptor in dispatcher.list_commands()] == ["excel_command"]


async def test_dispatch_routes_text_to_module(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge()
    seen = _install(monkeypatch, ParsedExcelCommand(action="save_spreadsheet", params={}), bridge)
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    response = await dispatcher.dispatch("excel_command", {"text": "сохрани"})

    assert response.status == CommandStatus.EXECUTED
    assert response.message == "Таблица сохранена"
    assert seen == ["сохрани"]


@pytest.mark.parametrize("params", [{}, {"text": ""}, {"text": None}])
async def test_dispatch_without_text_fails(monkeypatch: pytest.MonkeyPatch, params: dict[str, Any]) -> None:
    bridge = _FakeBridge()
    seen = _install(monkeypatch, None, bridge)
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    response = await dispatcher.dispatch("excel_command", params)

    assert response.status == CommandStatus.FAILED
    assert "text" in response.message
    assert seen == []
