from __future__ import annotations

from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.i18n import t
from core.models import CommandStatus
from modules.office_access import dispatcher as office_dispatcher
from modules.office_access import messages
from modules.office_access.bridge_client import OfficeAccessUnavailableError
from modules.office_access.command_parser import ParsedAccessCommand


class _FakeBridge:
    def __init__(self, response: dict[str, Any] | None = None, *, fail_on: str | None = None) -> None:
        self.response: dict[str, Any] = response if response is not None else {"status": "success", "data": {}}
        self.fail_on = fail_on
        self.ensure_calls: int = 0
        self.sent: list[tuple[str, dict[str, Any]]] = []

    async def ensure_bridge_running(self) -> None:
        self.ensure_calls += 1
        if self.fail_on == "ensure":
            raise OfficeAccessUnavailableError("bridge down")

    async def send_command(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.sent.append((action, params))
        if self.fail_on == "send":
            raise OfficeAccessUnavailableError("socket closed")
        return self.response


def _install(
    monkeypatch: pytest.MonkeyPatch,
    parsed: ParsedAccessCommand | None,
    bridge: _FakeBridge,
) -> list[str]:
    seen: list[str] = []

    async def _parse(text: str) -> ParsedAccessCommand | None:
        seen.append(text)
        return parsed

    monkeypatch.setattr(office_dispatcher.command_parser, "parse_command", _parse)
    monkeypatch.setattr(office_dispatcher, "office_access_bridge_client", bridge)
    return seen


SUCCESS_CASES: list[tuple[str, dict[str, Any], dict[str, Any], str]] = [
    ("open_database", {}, {"opened": "d.odb"}, "Открыта база d.odb"),
    ("save_database", {}, {}, "База данных сохранена"),
    ("close_database", {}, {}, "База данных закрыта"),
    ("create_table", {"name": "Клиенты"}, {}, "Таблица Клиенты создана"),
    ("delete_table", {"name": "Клиенты"}, {}, "Таблица Клиенты удалена"),
    ("list_tables", {}, {"tables": ["A", "B"]}, "Таблицы: A, B"),
    ("list_tables", {}, {}, "В базе нет таблиц."),
    ("insert_row", {}, {}, "Запись добавлена"),
    ("update_rows", {}, {}, "Записи обновлены"),
    ("delete_rows", {}, {}, "Записи удалены"),
    ("list_rows", {}, {"rows": []}, "Записей не найдено."),
    (
        "list_rows",
        {},
        {"columns": ["id", "name"], "rows": [{"id": 1, "name": "Аня"}, {"id": 2}]},
        "Нашёл 2 записи. 1. id: 1, name: Аня 2. id: 2, name: ",
    ),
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
    seen = _install(monkeypatch, ParsedAccessCommand(action=action, params=params), bridge)

    assert await office_dispatcher.process_access_command("фраза") == expected
    assert seen == ["фраза"]
    assert bridge.ensure_calls == 1
    assert bridge.sent == [(action, params)]


async def test_success_with_missing_data_uses_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge({"status": "success", "data": None})
    _install(monkeypatch, ParsedAccessCommand(action="open_database", params={}), bridge)

    assert await office_dispatcher.process_access_command("открой") == "Открыта база"


async def test_unparsed_text_never_touches_bridge(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge()
    _install(monkeypatch, None, bridge)

    expected = "Не понял, что нужно сделать с базой данных."
    assert await office_dispatcher.process_access_command("абракадабра") == expected
    assert bridge.ensure_calls == 0
    assert bridge.sent == []


@pytest.mark.parametrize("fail_on", ["ensure", "send"])
async def test_bridge_unavailable_returns_retry_message(monkeypatch: pytest.MonkeyPatch, fail_on: str) -> None:
    bridge = _FakeBridge(fail_on=fail_on)
    _install(monkeypatch, ParsedAccessCommand(action="open_database", params={}), bridge)

    assert await office_dispatcher.process_access_command("открой") == t(messages.UNAVAILABLE)
    assert bridge.sent == ([] if fail_on == "ensure" else [("open_database", {})])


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
    _install(monkeypatch, ParsedAccessCommand(action="open_database", params={}), _FakeBridge(response))

    assert await office_dispatcher.process_access_command("открой") == expected


def test_register_commands_registers_single_safe_command() -> None:
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    assert dispatcher.is_registered("access_command")
    assert dispatcher.is_dangerous("access_command") is False
    assert [descriptor.name for descriptor in dispatcher.list_commands()] == ["access_command"]


async def test_dispatch_routes_text_to_module(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge()
    seen = _install(monkeypatch, ParsedAccessCommand(action="save_database", params={}), bridge)
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    response = await dispatcher.dispatch("access_command", {"text": "сохрани"})

    assert response.status == CommandStatus.EXECUTED
    assert response.message == "База данных сохранена"
    assert seen == ["сохрани"]


@pytest.mark.parametrize("params", [{}, {"text": ""}, {"text": None}])
async def test_dispatch_without_text_fails(monkeypatch: pytest.MonkeyPatch, params: dict[str, Any]) -> None:
    bridge = _FakeBridge()
    seen = _install(monkeypatch, None, bridge)
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    response = await dispatcher.dispatch("access_command", params)

    assert response.status == CommandStatus.FAILED
    assert "text" in response.message
    assert seen == []
