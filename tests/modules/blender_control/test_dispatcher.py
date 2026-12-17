from __future__ import annotations

from typing import Any

import pytest

from core.dispatcher import CommandDispatcher
from core.i18n import t
from core.models import CommandStatus
from modules.blender_control import dispatcher as blender_dispatcher
from modules.blender_control import messages
from modules.blender_control.command_parser import BlenderSession
from modules.blender_control.ws_client import BlenderUnavailableError


class _FakeClient:
    def __init__(self, *, connected: bool = True, response: dict[str, Any] | None = None) -> None:
        self.connected = connected
        self.response = response if response is not None else {"status": "success", "message": "", "data": {}}
        self.error: Exception | None = None
        self.sent: list[tuple[str, dict[str, Any]]] = []
        self.health_checks = 0

    async def is_blender_connected(self) -> bool:
        self.health_checks += 1
        return self.connected

    async def send_command(self, action: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self.sent.append((action, dict(params or {})))
        if self.error is not None:
            raise self.error
        return self.response


class _FakeAdapter:
    def __init__(self, reply: str | Exception) -> None:
        self.reply = reply
        self.prompts: list[str] = []

    async def send_prompt(self, prompt: str, fast_mode: bool = False) -> str:
        self.prompts.append(prompt)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def session(monkeypatch: pytest.MonkeyPatch) -> BlenderSession:
    fresh = BlenderSession()
    monkeypatch.setattr(blender_dispatcher, "blender_session", fresh)
    return fresh


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, session: BlenderSession) -> _FakeClient:
    fake = _FakeClient()
    monkeypatch.setattr(blender_dispatcher, "blender_ws_client", fake)
    return fake


@pytest.fixture
def no_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(blender_dispatcher, "free_api_first_chain", lambda: [])


def _use_ai(monkeypatch: pytest.MonkeyPatch, reply: str | Exception) -> _FakeAdapter:
    adapter = _FakeAdapter(reply)
    monkeypatch.setattr(blender_dispatcher, "free_api_first_chain", lambda: [adapter])
    return adapter


@pytest.mark.parametrize(
    ("text", "action", "params"),
    [
        ("создай куб", "create_primitive", {"type": "cube"}),
        ("сделай сферу размером 2", "create_primitive", {"type": "sphere", "size": 2.0}),
        ("удали MyCube", "delete_object", {"name": "MyCube"}),
        ("переименуй Cube в Table", "rename_object", {"old_name": "Cube", "new_name": "Table"}),
        ("перейди на кадр 42", "set_current_frame", {"frame": 42}),
    ],
)
async def test_rule_based_commands_are_routed_to_blender(
    client: _FakeClient, no_ai: None, text: str, action: str, params: dict[str, Any]
) -> None:
    await blender_dispatcher.process_blender_command(text)

    assert client.sent == [(action, params)]


async def test_create_success_message_and_session_update(
    client: _FakeClient, session: BlenderSession, no_ai: None
) -> None:
    client.response = {"status": "success", "message": "", "data": {"name": "Cube.001"}}

    message = await blender_dispatcher.process_blender_command("создай куб")

    assert message == "Готово, создан объект Cube.001"
    assert session.last_active_object == "Cube.001"


async def test_follow_up_pronoun_uses_last_active_object(
    client: _FakeClient, session: BlenderSession, no_ai: None
) -> None:
    client.response = {"status": "success", "message": "", "data": {"name": "Cube"}}
    await blender_dispatcher.process_blender_command("создай куб")
    client.response = {"status": "success", "message": "", "data": {}}

    message = await blender_dispatcher.process_blender_command("удали его")

    assert client.sent[-1] == ("delete_object", {"name": "Cube"})
    assert message == "Объект Cube удалён"


async def test_rename_updates_session_to_new_name(client: _FakeClient, session: BlenderSession, no_ai: None) -> None:
    client.response = {"status": "success", "message": "", "data": {"new_name": "Table"}}

    message = await blender_dispatcher.process_blender_command("переименуй Cube в Table")

    assert message == "Объект переименован в Table"
    assert session.last_active_object == "Table"


async def test_pronoun_without_context_asks_for_object(client: _FakeClient, no_ai: None) -> None:
    message = await blender_dispatcher.process_blender_command("удали его")

    assert "к какому объекту" in message
    assert client.sent == []
    assert client.health_checks == 0


async def test_unrecognised_text_without_ai_is_reported(client: _FakeClient, no_ai: None) -> None:
    message = await blender_dispatcher.process_blender_command("расскажи анекдот")

    assert message == "Не удалось распознать команду для Blender."
    assert client.sent == []


async def test_disconnected_blender_is_reported_without_sending(
    monkeypatch: pytest.MonkeyPatch, client: _FakeClient, no_ai: None
) -> None:
    client.connected = False

    message = await blender_dispatcher.process_blender_command("создай куб")

    assert message == t(messages.NOT_CONNECTED)
    assert client.sent == []


async def test_send_failure_is_reported_as_not_connected(client: _FakeClient, no_ai: None) -> None:
    client.error = BlenderUnavailableError("timeout")

    message = await blender_dispatcher.process_blender_command("создай куб")

    assert message == t(messages.NOT_CONNECTED)


async def test_blender_side_error_is_spoken_and_session_untouched(
    client: _FakeClient, session: BlenderSession, no_ai: None
) -> None:
    client.response = {"status": "error", "message": "Объект не найден", "data": {"name": "Ghost"}}

    message = await blender_dispatcher.process_blender_command("удали Ghost")

    assert message == "Ошибка в Blender: Объект не найден"
    assert session.last_active_object is None


async def test_blender_error_without_message_uses_placeholder(client: _FakeClient, no_ai: None) -> None:
    client.response = {"status": "error", "data": None}

    message = await blender_dispatcher.process_blender_command("создай куб")

    assert message == "Ошибка в Blender: неизвестная ошибка"


async def test_ai_fallback_structures_unknown_phrase(monkeypatch: pytest.MonkeyPatch, client: _FakeClient) -> None:
    adapter = _use_ai(monkeypatch, 'Вот ответ: {"action": "undo", "params": {}} готово')

    message = await blender_dispatcher.process_blender_command("откати последнее изменение")

    assert client.sent == [("undo", {})]
    assert message == "Действие отменено"
    assert "откати последнее изменение" in adapter.prompts[0]


@pytest.mark.parametrize(
    "reply",
    [
        '{"action": "rm_rf", "params": {}}',
        '{"action": null, "params": {}}',
        "no json here",
        "{broken json}",
        RuntimeError("provider down"),
    ],
)
async def test_ai_fallback_rejects_unknown_or_invalid_answers(
    monkeypatch: pytest.MonkeyPatch, client: _FakeClient, reply: str | Exception
) -> None:
    _use_ai(monkeypatch, reply)

    message = await blender_dispatcher.process_blender_command("сделай что-нибудь странное")

    assert message == "Не удалось распознать команду для Blender."
    assert client.sent == []


async def test_ai_fallback_non_dict_params_become_empty(monkeypatch: pytest.MonkeyPatch, client: _FakeClient) -> None:
    _use_ai(monkeypatch, '{"action": "get_render_status", "params": ["x"]}')
    client.response = {"status": "success", "message": "", "data": {"state": "running"}}

    message = await blender_dispatcher.process_blender_command("как там рендер")

    assert client.sent == [("get_render_status", {})]
    assert message == "Рендер ещё выполняется"


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("done", "Рендер завершён"),
        ("idle", "Рендер ещё не запускался"),
        ("weird", "Не удалось определить статус рендера"),
    ],
)
def test_render_status_messages(state: str, expected: str) -> None:
    assert blender_dispatcher._success_message("get_render_status", {}, {"state": state}) == expected


def test_every_known_action_has_a_specific_success_message() -> None:
    for action in blender_dispatcher._ACTIONS_HELP:
        message = blender_dispatcher._success_message(action, {}, {"state": "done"})
        assert message != "Готово.", action


async def test_registered_command_requires_text_and_returns_message(client: _FakeClient, no_ai: None) -> None:
    dispatcher = CommandDispatcher()
    blender_dispatcher.register_commands(dispatcher)

    missing = await dispatcher.dispatch("blender_command", {})
    ok = await dispatcher.dispatch("blender_command", {"text": "создай куб"})

    assert missing.status == CommandStatus.FAILED
    assert "text" in missing.message
    assert ok.status == CommandStatus.EXECUTED
    assert ok.message.startswith("Готово, создан объект")
    assert dispatcher.is_dangerous("blender_command") is False
