from __future__ import annotations

from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.i18n import t
from core.models import CommandStatus
from modules.office_impress import dispatcher as office_dispatcher
from modules.office_impress import messages
from modules.office_impress.bridge_client import OfficeImpressUnavailableError
from modules.office_impress.command_parser import ParsedImpressCommand


class _FakeBridge:
    def __init__(self, response: dict[str, Any] | None = None, *, fail_on: str | None = None) -> None:
        self.response: dict[str, Any] = response if response is not None else {"status": "success", "data": {}}
        self.fail_on = fail_on
        self.ensure_calls: int = 0
        self.sent: list[tuple[str, dict[str, Any]]] = []

    async def ensure_bridge_running(self) -> None:
        self.ensure_calls += 1
        if self.fail_on == "ensure":
            raise OfficeImpressUnavailableError("bridge down")

    async def send_command(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.sent.append((action, params))
        if self.fail_on == "send":
            raise OfficeImpressUnavailableError("socket closed")
        return self.response


def _install(
    monkeypatch: pytest.MonkeyPatch,
    parsed: ParsedImpressCommand | None,
    bridge: _FakeBridge,
) -> list[str]:
    seen: list[str] = []

    async def _parse(text: str) -> ParsedImpressCommand | None:
        seen.append(text)
        return parsed

    monkeypatch.setattr(office_dispatcher.command_parser, "parse_command", _parse)
    monkeypatch.setattr(office_dispatcher, "office_impress_bridge_client", bridge)
    return seen


SUCCESS_CASES: list[tuple[str, dict[str, Any], dict[str, Any], str]] = [
    ("open_presentation", {}, {"opened": "c.odp"}, "Открыт c.odp"),
    ("save_presentation", {}, {}, "Презентация сохранена"),
    ("close_presentation", {}, {}, "Презентация закрыта"),
    ("impress_undo", {}, {}, "Действие отменено"),
    ("impress_redo", {}, {}, "Действие повторено"),
    ("add_slide", {}, {"index": 3}, "Добавлен слайд 3"),
    ("add_slide", {}, {}, "Добавлен слайд"),
    ("delete_slide", {}, {}, "Слайд удалён"),
    ("duplicate_slide", {}, {}, "Слайд продублирован"),
    ("go_to_slide", {"index": 2}, {}, "Переключено на другой слайд"),
    ("set_slide_title", {"text": "T"}, {}, "Заголовок обновлён"),
    ("set_slide_body", {"text": "B"}, {}, "Текст слайда обновлён"),
    ("set_slide_layout", {}, {}, "Макет слайда изменён"),
    ("set_slide_text_format", {}, {}, "Форматирование применено"),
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
    seen = _install(monkeypatch, ParsedImpressCommand(action=action, params=params), bridge)

    assert await office_dispatcher.process_impress_command("фраза") == expected
    assert seen == ["фраза"]
    assert bridge.ensure_calls == 1
    assert bridge.sent == [(action, params)]


async def test_success_with_missing_data_uses_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge({"status": "success", "data": None})
    _install(monkeypatch, ParsedImpressCommand(action="open_presentation", params={}), bridge)

    assert await office_dispatcher.process_impress_command("открой") == "Открыт файл"


async def test_unparsed_text_never_touches_bridge(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge()
    _install(monkeypatch, None, bridge)

    assert await office_dispatcher.process_impress_command("абракадабра") == "Не понял, что нужно сделать в Impress."
    assert bridge.ensure_calls == 0
    assert bridge.sent == []


@pytest.mark.parametrize("fail_on", ["ensure", "send"])
async def test_bridge_unavailable_returns_retry_message(monkeypatch: pytest.MonkeyPatch, fail_on: str) -> None:
    bridge = _FakeBridge(fail_on=fail_on)
    _install(monkeypatch, ParsedImpressCommand(action="open_presentation", params={}), bridge)

    assert await office_dispatcher.process_impress_command("открой") == t(messages.UNAVAILABLE)
    assert bridge.sent == ([] if fail_on == "ensure" else [("open_presentation", {})])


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
    _install(monkeypatch, ParsedImpressCommand(action="open_presentation", params={}), _FakeBridge(response))

    assert await office_dispatcher.process_impress_command("открой") == expected


def test_register_commands_registers_single_safe_command() -> None:
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    assert dispatcher.is_registered("impress_command")
    assert dispatcher.is_dangerous("impress_command") is False
    assert [descriptor.name for descriptor in dispatcher.list_commands()] == ["impress_command"]


async def test_dispatch_routes_text_to_module(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = _FakeBridge()
    seen = _install(monkeypatch, ParsedImpressCommand(action="save_presentation", params={}), bridge)
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    response = await dispatcher.dispatch("impress_command", {"text": "сохрани"})

    assert response.status == CommandStatus.EXECUTED
    assert response.message == "Презентация сохранена"
    assert seen == ["сохрани"]


@pytest.mark.parametrize("params", [{}, {"text": ""}, {"text": None}])
async def test_dispatch_without_text_fails(monkeypatch: pytest.MonkeyPatch, params: dict[str, Any]) -> None:
    bridge = _FakeBridge()
    seen = _install(monkeypatch, None, bridge)
    dispatcher = CommandDispatcher()
    office_dispatcher.register_commands(dispatcher)

    response = await dispatcher.dispatch("impress_command", params)

    assert response.status == CommandStatus.FAILED
    assert "text" in response.message
    assert seen == []
